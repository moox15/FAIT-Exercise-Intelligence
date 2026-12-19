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


def live_frame_quality(image_landmarks, *, width, height, declared_view):
    """Fail-closed per-frame gate; not a scientific form or camera-view validator."""
    if declared_view != "side":
        return False, "هذا النموذج التجريبي يتطلب زاوية جانبية"
    if width <= 0 or height <= 0:
        return False, "أبعاد إطار الكاميرا غير صالحة"
    for name in REQUIRED_IMAGE_LANDMARKS:
        point = image_landmarks.get(name)
        if not point:
            return False, "بعض نقاط الجسم المطلوبة غير ظاهرة"
        visibility = point.get("visibility")
        if visibility is None or not 0.0 <= float(visibility) <= 1.0:
            return False, "بيانات وضوح نقاط الجسم غير متاحة"
        if float(visibility) < 0.5:
            return False, "ابتعد قليلًا أو حسّن الإضاءة لإظهار الجسم"
        x, y = float(point["x"]), float(point["y"])
        if not (0.02 <= x <= 0.98 and 0.02 <= y <= 0.98):
            return False, "اجعل الجسم كاملًا داخل إطار الكاميرا"
    return True, "جودة الإطار مناسبة مبدئيًا"


class LiveSquatProcessor(VideoProcessorBase):
    """Stateful MediaPipe VIDEO-mode processor; one instance per webcam session."""

    def __init__(self, model_path: str, declared_view: str = "side"):
        self._lock = threading.Lock()
        self._declared_view = declared_view
        self._counter = SquatRepCounter()
        self._last_timestamp_ms = -1
        self._status = "في انتظار تشغيل الكاميرا"
        self._rep_state = {
            "rep_count": 0,
            "phase": "waiting_for_top",
            "event": "none",
            "smoothed_knee_angle_degrees": None,
            "valid": False,
        }
        self._detected_frames = 0
        self._processed_frames = 0
        self._closed = False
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
                "phase_ar": PHASE_LABELS_AR.get(self._rep_state.get("phase"), "غير معروف"),
                "assessment_status": "experimental_rep_tracking_not_form_assessment",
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
                image_named,
                width=width,
                height=height,
                declared_view=self._declared_view,
            )
            kinematics = extract_squat_kinematics(world_named)
            angles = kinematics["angles"]
            bilateral_valid = (
                quality_ok
                and angles["left_knee"]["valid"]
                and angles["right_knee"]["valid"]
            )
            bilateral_mean = (
                (angles["left_knee"]["value_degrees"]
                 + angles["right_knee"]["value_degrees"]) / 2.0
                if bilateral_valid else None
            )
            rep_state = self._counter.update(
                bilateral_mean, timestamp_ms, valid=bilateral_valid
            )
            if not quality_ok:
                status = quality_message
            elif not bilateral_valid:
                status = "الجسم ظاهر، لكن قياس الركبتين غير مكتمل — ثبّت وضعك وحسّن الإضاءة"
            else:
                status = "التتبّع المباشر يعمل — الحركة مرصودة"
            color = (70, 220, 150) if bilateral_valid else (80, 170, 240)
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
