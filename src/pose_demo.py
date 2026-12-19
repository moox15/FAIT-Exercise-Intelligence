"""Run MediaPipe Pose Landmarker on a webcam or video file.

Examples:
    python src/pose_demo.py --source 0
    python src/pose_demo.py --source path/to/video.mp4
    python src/pose_demo.py --source 0 --output outputs/session.jsonl
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import mediapipe as mp

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL = ROOT / "models" / "pose_landmarker_lite.task"

POSE_CONNECTIONS = mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS
BaseOptions = mp.tasks.BaseOptions
PoseLandmarker = mp.tasks.vision.PoseLandmarker
PoseLandmarkerOptions = mp.tasks.vision.PoseLandmarkerOptions
RunningMode = mp.tasks.vision.RunningMode


def parse_source(value: str) -> int | str:
    """Treat numeric sources as camera indices; otherwise use a path/URL."""
    return int(value) if value.isdigit() else value


def landmark_to_dict(index: int, landmark: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": index,
        "x": float(landmark.x),
        "y": float(landmark.y),
        "z": float(landmark.z),
    }
    visibility = getattr(landmark, "visibility", None)
    presence = getattr(landmark, "presence", None)
    if visibility is not None:
        item["visibility"] = float(visibility)
    if presence is not None:
        item["presence"] = float(presence)
    return item


def draw_pose(frame, landmarks) -> None:
    """Draw the 33-point pose and connections on the BGR frame."""
    height, width = frame.shape[:2]
    points: dict[int, tuple[int, int]] = {}

    for index, landmark in enumerate(landmarks):
        x = int(landmark.x * width)
        y = int(landmark.y * height)
        points[index] = (x, y)
        visibility = getattr(landmark, "visibility", 1.0)
        if visibility is None or visibility >= 0.35:
            cv2.circle(frame, (x, y), 4, (40, 220, 80), -1)

    for connection in POSE_CONNECTIONS:
        start = int(connection.start)
        end = int(connection.end)
        if start in points and end in points:
            cv2.line(frame, points[start], points[end], (255, 180, 30), 2)


def write_jsonl_record(handle, frame_index: int, timestamp_ms: int, pose_landmarks) -> None:
    record = {
        "schema_version": "0.1",
        "frame_index": frame_index,
        "timestamp_ms": timestamp_ms,
        "pose_provider": "mediapipe_pose_landmarker",
        "landmark_schema": "mediapipe_pose_33",
        "coordinate_space": "image_normalized",
        "landmarks": [landmark_to_dict(i, lm) for i, lm in enumerate(pose_landmarks)],
    }
    handle.write(json.dumps(record, separators=(",", ":")) + "\n")
    handle.flush()


def main() -> int:
    parser = argparse.ArgumentParser(description="FAIT MediaPipe Pose Estimation Demo")
    parser.add_argument("--source", default="0", help="Camera index (0) or video file path")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL, help="Path to .task model")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSONL output path")
    parser.add_argument("--min-detection", type=float, default=0.5)
    parser.add_argument("--min-presence", type=float, default=0.5)
    parser.add_argument("--min-tracking", type=float, default=0.5)
    args = parser.parse_args()

    if not args.model.is_file():
        print("Pose model not found.")
        print("Run: python scripts/download_pose_model.py")
        return 2

    source = parse_source(args.source)
    capture = cv2.VideoCapture(source)
    if not capture.isOpened():
        print(f"Could not open video source: {args.source}")
        return 2

    output_handle = None
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        output_handle = args.output.open("w", encoding="utf-8")

    options = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(args.model)),
        running_mode=RunningMode.VIDEO,
        num_poses=1,
        min_pose_detection_confidence=args.min_detection,
        min_pose_presence_confidence=args.min_presence,
        min_tracking_confidence=args.min_tracking,
    )

    frame_index = 0
    start_time = time.perf_counter()
    last_timestamp_ms = -1

    try:
        with PoseLandmarker.create_from_options(options) as landmarker:
            while True:
                ok, frame = capture.read()
                if not ok:
                    break

                frame_index += 1
                # Use a monotonic timestamp because VIDEO mode requires increasing timestamps.
                timestamp_ms = max(
                    int((time.perf_counter() - start_time) * 1000),
                    last_timestamp_ms + 1,
                )
                last_timestamp_ms = timestamp_ms

                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                result = landmarker.detect_for_video(mp_image, timestamp_ms)

                if result.pose_landmarks:
                    pose = result.pose_landmarks[0]
                    draw_pose(frame, pose)
                    if output_handle:
                        write_jsonl_record(output_handle, frame_index, timestamp_ms, pose)
                    status = f"Pose detected | {len(pose)} landmarks"
                else:
                    status = "No pose detected"

                cv2.putText(
                    frame, status, (15, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (50, 230, 90), 2, cv2.LINE_AA
                )
                cv2.imshow("FAIT - Pose Estimation (press Q to quit)", frame)

                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    except KeyboardInterrupt:
        print("Stopped by user.")
    finally:
        capture.release()
        cv2.destroyAllWindows()
        if output_handle:
            output_handle.close()

    print(f"Processed {frame_index} frames.")
    if args.output:
        print(f"Landmark data saved to: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
