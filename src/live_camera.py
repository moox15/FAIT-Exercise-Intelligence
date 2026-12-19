"""Browser-webcam live pose processing for the local FAIT Streamlit app."""
from __future__ import annotations

import threading
import time
from pathlib import Path

import av
import cv2
import mediapipe as mp
import numpy as np
from streamlit_webrtc import VideoProcessorBase

from src.kinematics.exercise_features import extract_squat_kinematics
from src.kinematics.squat_state_machine import SquatRepCounter
from src.pose.landmark_adapter import mediapipe_landmarks_to_named

REQUIRED_IMAGE_LANDMARKS = (
    "left_shoulder", "right_shoulder",
    "left_hip", "right_hip",
    "left_knee", "right_knee",
    "left_ankle", "right_ankle",
)

PHASE_LABELS_AR = {
    "waiting_for_top": "في انتظار وضع البداية",
    "setup": "وضع البداية",
    "descent": "النزول",
    "bottom_transition": "أدنى نقطة",
    "ascent": "الصعود",
    "return_to_top": "العودة لوضع البداية",
}


def select_visible_squat_side(image_landmarks, *, minimum_visibility=0.5):
    """Choose the clearer side-view chain; do not require the occluded far side."""
    candidates = []
    for side in ("left", "right"):
        names = (f"{side}_shoulder", f"{side}_hip", f"{side}_knee", f"{side}_ankle")
        points = [image_landmarks.get(name) for name in names]
        if any(point is None for point in points):
            continue
        values = [point.get("visibility") for point in points]
        if any(value is None for value in values):
            continue
        values = [float(value) for value in values]
        if any(not 0.0 <= value <= 1.0 or value < minimum_visibility for value in values):
            continue
        if any(not (0.02 <= float(p["x"]) <= 0.98 and 0.02 <= float(p["y"]) <= 0.98)
               for p in points):
            continue
        candidates.append((sum(values) / len(values), side))
    return max(candidates)[1] if candidates else None


def live_frame_quality(image_landmarks, *, width, height, declared_view):
    """Fail-closed gate for one visible body chain, not a form-quality validator."""
    if declared_view != "side":
        return False, "هذا النموذج التجريبي يتطلب زاوية جانبية"
    if width <= 0 or height <= 0:
        return False, "أبعاد إطار الكاميرا غير صالحة"
    side = select_visible_squat_side(image_landmarks)
    if side is None:
        return False, "أظهر جانبًا واحدًا كاملًا من الكتف حتى القدم، وحسّن الإضاءة"
    return True, f"جودة الإطار مناسبة مبدئيًا — الجانب {side}"


class LiveSquatProcessor(VideoProcessorBase):
    """Stateful MediaPipe VIDEO-mode processor; one instance per webcam session."""

    def __init__(self, model_path: str, declared_view: str = "side"):
        self._lock = threading.Lock()
        self._declared_view = declared_view
        self._counter = SquatRepCounter()
        self._last_timestamp_ms = -1
        self._active_side = None
        self._last_event = "none"
        self._event_sequence = 0
        self._status = "في انتظار تشغيل الكاميرا"
        self._rep_state = {
            "rep_count": 0,
            "phase": "waiting_for_top",
            "event": "none",
            "smoothed_knee_angle_degrees": None,
            "valid": False,
            "active_side": None,
        }
        self._detected_frames = 0
        self._processed_frames = 0
        self._closed = False
        self._session_started_ms = None
        self._angle_samples = []
        self._event_log = []
        self._finalized_attempts = []
        self._session_finalized = False
        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)

    def snapshot(self):
        with self._lock:
            return {
                **self._rep_state,
                "status": self._status,
                "detected_frames": self._detected_frames,
                "processed_frames": self._processed_frames,
                "active_side": self._active_side,
                "event_sequence": self._event_sequence,
                "last_event": self._last_event,
                "phase_ar": PHASE_LABELS_AR.get(self._rep_state.get("phase"), "غير معروف"),
                "assessment_status": "experimental_rep_tracking_not_form_assessment",
                "session_started_ms": self._session_started_ms,
                "session_duration_seconds": (
                    max(0.0, (self._last_timestamp_ms - self._session_started_ms) / 1000.0)
                    if self._session_started_ms is not None and self._last_timestamp_ms >= 0 else 0.0
                ),
                "angle_sample_count": len(self._angle_samples),
                "angle_mean_degrees": (
                    sum(self._angle_samples) / len(self._angle_samples) if self._angle_samples else None
                ),
                "angle_min_degrees": min(self._angle_samples) if self._angle_samples else None,
                "angle_max_degrees": max(self._angle_samples) if self._angle_samples else None,
                "event_log": list(self._event_log),
                "finalized_attempts": list(self._finalized_attempts),
                "session_finalized": self._session_finalized,
                "last_event_ar": (
                    "اكتملت دورة حركة — تم تحديث العدّاد التجريبي"
                    if self._rep_state.get("event") == "rep_completed"
                    else ""
                ),
            }

    def recv(self, frame):
        image = frame.to_ndarray(format="bgr24")
        height, width = image.shape[:2]
        timestamp_ms = max(
            int(time.monotonic_ns() // 1_000_000),
            self._last_timestamp_ms + 1,
        )
        self._last_timestamp_ms = timestamp_ms
        if self._session_started_ms is None:
            self._session_started_ms = timestamp_ms

        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(mp_image, timestamp_ms)

        status = "لم يتم رصد الجسم"
        color = (80, 170, 240)
        if result.pose_landmarks:
            pose = result.pose_landmarks[0]
            world_pose = result.pose_world_landmarks[0] if result.pose_world_landmarks else None
            image_named = mediapipe_landmarks_to_named(
                pose, coordinate_space="normalized_image"
            )
            world_named = (
                mediapipe_landmarks_to_named(
                    world_pose, coordinate_space="mediapipe_world"
                ) if world_pose else {}
            )
            quality_ok, quality_message = live_frame_quality(
                image_named, width=width, height=height,
                declared_view=self._declared_view,
            )
            selected_side = select_visible_squat_side(image_named)
            # Keep the chosen side stable; the far leg may be occluded in a side view.
            if self._active_side and image_named.get(
                f"{self._active_side}_knee", {}
            ).get("visibility", 0) >= 0.5:
                selected_side = self._active_side
            elif selected_side:
                self._active_side = selected_side
            angle_key = f"{selected_side}_knee" if selected_side else None
            knee_angle = None
            angle_valid = False
            if angle_key:
                angle_item = extract_squat_kinematics(world_named)["angles"][angle_key]
                angle_valid = bool(angle_item["valid"])
                knee_angle = angle_item["value_degrees"] if angle_valid else None
            tracking_valid = quality_ok and angle_valid
            rep_state = self._counter.update(
                knee_angle, timestamp_ms, valid=tracking_valid
            )
            if not quality_ok:
                status = quality_message
            elif not angle_valid:
                status = "النقاط ظاهرة، لكن زاوية الركبة ثلاثية الأبعاد غير متاحة — ثبّت وضعك"
            else:
                status = "التتبّع وقياس زاوية الركبة يعملان — العدّ تجريبي"
            color = (70, 220, 150) if tracking_valid else (80, 170, 240)
            points = {}
            for index, landmark in enumerate(pose):
                px, py = int(landmark.x * width), int(landmark.y * height)
                points[index] = (px, py)
                visibility = getattr(landmark, "visibility", None)
                if visibility is not None and visibility >= 0.35:
                    cv2.circle(image, (px, py), max(2, width // 400),
                               (70, 220, 150), -1, cv2.LINE_AA)
            for edge in mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS:
                start, end = int(edge.start), int(edge.end)
                if start in points and end in points:
                    cv2.line(image, points[start], points[end],
                             (255, 190, 85), max(1, width // 700), cv2.LINE_AA)
            with self._lock:
                self._detected_frames += 1
                self._rep_state = rep_state
                self._status = status
                self._last_event = rep_state.get("event", "none")
                if tracking_valid and knee_angle is not None:
                    self._angle_samples.append(float(knee_angle))
                    if len(self._angle_samples) > 20000:
                        self._angle_samples = self._angle_samples[-20000:]
                if self._last_event != "none":
                    self._event_sequence += 1
                    self._event_log.append({
                        "event": self._last_event,
                        "elapsed_seconds": round(
                            (timestamp_ms - self._session_started_ms) / 1000.0, 3
                        ),
                        "rep_count": int(rep_state.get("rep_count", 0)),
                        "phase": rep_state.get("phase"),
                        "knee_angle_degrees": (
                            round(float(knee_angle), 1) if knee_angle is not None else None
                        ),
                    })
                self._processed_frames += 1
        else:
            rep_state = self._counter.update(None, timestamp_ms, valid=False)
            with self._lock:
                self._rep_state = rep_state
                self._status = status
                self._processed_frames += 1

        # Keep the overlay readable and language-neutral; detailed Arabic metrics
        # are rendered in the Streamlit panel beside the live camera.
        state = self.snapshot()
        cv2.rectangle(image, (0, 0), (width, 76), (20, 27, 43), -1)
        cv2.putText(
            image, f"FAIT LIVE  |  REPS: {state['rep_count']}",
            (16, 29), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (90, 235, 190), 2,
            cv2.LINE_AA,
        )
        phase = str(state["phase"]).replace("_", " ").upper()
        cv2.putText(
            image, f"PHASE: {phase}",
            (16, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA,
        )
        output_frame = av.VideoFrame.from_ndarray(image, format="bgr24")
        output_frame.pts = frame.pts
        output_frame.time_base = frame.time_base
        return output_frame

    def finalize_session(self):
        """Freeze a final session snapshot for the post-workout report."""
        with self._lock:
            if not self._session_finalized:
                try:
                    self._finalized_attempts = self._counter.finalize(
                        self._last_timestamp_ms if self._last_timestamp_ms >= 0 else None
                    )
                except Exception:
                    self._finalized_attempts = []
                self._session_finalized = True
        # snapshot() acquires the same lock, so call it after leaving the block.
        return self.snapshot()

    def on_ended(self):
        self.close()

    def close(self):
        if not self._closed:
            self._closed = True
            try:
                self._landmarker.close()
            except Exception:
                pass

    def __del__(self):
        self.close()
