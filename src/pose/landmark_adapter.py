"""Adapters from MediaPipe Pose's 33-point schema to named landmarks."""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

# MediaPipe Pose landmark indices (BlazePose): https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker
MEDIAPIPE_POSE_33 = {
    "nose": 0,
    "left_shoulder": 11, "right_shoulder": 12,
    "left_elbow": 13, "right_elbow": 14,
    "left_wrist": 15, "right_wrist": 16,
    "left_hip": 23, "right_hip": 24,
    "left_knee": 25, "right_knee": 26,
    "left_ankle": 27, "right_ankle": 28,
    "left_heel": 29, "right_heel": 30,
    "left_foot_index": 31, "right_foot_index": 32,
}


def mediapipe_landmarks_to_named(
    landmarks: Sequence[Any] | Mapping[int, Any],
    *,
    coordinate_space: str = "mediapipe_world",
) -> dict[str, dict[str, float]]:
    """Convert MediaPipe's indexed landmarks to named coordinate records.

    Accepts MediaPipe landmark objects or mappings containing x/y/z and
    optional visibility/presence. Missing indices are omitted, never guessed.
    """
    named: dict[str, dict[str, float]] = {}
    for name, index in MEDIAPIPE_POSE_33.items():
        try:
            lm = landmarks[index]
        except (IndexError, KeyError, TypeError):
            continue
        try:
            record = {axis: float(getattr(lm, axis) if not isinstance(lm, Mapping) else lm[axis])
                      for axis in ("x", "y", "z")}
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
        if not all(math.isfinite(value) for value in record.values()):
            raise ValueError(f"landmark {name} contains a non-finite coordinate")
        for key in ("visibility", "presence"):
            value = (lm.get(key) if isinstance(lm, Mapping) else getattr(lm, key, None))
            if value is not None:
                try:
                    confidence = float(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"landmark {name}.{key} must be numeric") from exc
                if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                    raise ValueError(f"landmark {name}.{key} must be finite and in [0, 1]")
                record[key] = confidence
        record["coordinate_space"] = coordinate_space
        named[name] = record
    return named
