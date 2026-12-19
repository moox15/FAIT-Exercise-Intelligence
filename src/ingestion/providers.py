"""Explicit provider-to-FAIT landmark mapping adapters.

Mappings are configuration, not claims that providers share equivalent topology.
Unmapped landmarks are reported and never synthesized.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
import math
from typing import Any

MEDIAPIPE_POSE_33_INDEX_TO_NAME = {
    0: "nose",
    1: "left_eye_inner", 2: "left_eye", 3: "left_eye_outer",
    4: "right_eye_inner", 5: "right_eye", 6: "right_eye_outer",
    7: "left_ear", 8: "right_ear", 9: "mouth_left", 10: "mouth_right",
    11: "left_shoulder", 12: "right_shoulder",
    13: "left_elbow", 14: "right_elbow",
    15: "left_wrist", 16: "right_wrist",
    17: "left_pinky", 18: "right_pinky",
    19: "left_index", 20: "right_index",
    21: "left_thumb", 22: "right_thumb",
    23: "left_hip", 24: "right_hip",
    25: "left_knee", 26: "right_knee",
    27: "left_ankle", 28: "right_ankle",
    29: "left_heel", 30: "right_heel",
    31: "left_foot_index", 32: "right_foot_index",
}


def map_indexed_landmarks(
    landmarks: Sequence[Any] | Mapping[int, Any],
    index_to_name: Mapping[int, str],
    *,
    coordinate_space: str,
    source_schema: str,
) -> dict[str, Any]:
    """Map explicitly configured source indices to stable named records."""
    if not coordinate_space.strip() or not source_schema.strip():
        raise ValueError("coordinate_space and source_schema must be explicit")
    names = list(index_to_name.values())
    indices = list(index_to_name.keys())
    if any(isinstance(index, bool) or not isinstance(index, int) or index < 0 for index in indices):
        raise ValueError("source landmark indices must be non-negative integers")
    if len(set(indices)) != len(indices) or len(set(names)) != len(names):
        raise ValueError("source indices and target names must be unique")
    if any(not isinstance(name, str) or not name.strip() for name in names):
        raise ValueError("target landmark names must be non-empty strings")

    mapped: list[dict[str, Any]] = []
    missing: list[str] = []
    available_indices = set(landmarks.keys()) if isinstance(landmarks, Mapping) else set(range(len(landmarks)))
    for source_index, target_name in sorted(index_to_name.items()):
        try:
            item = landmarks[source_index]
        except (IndexError, KeyError, TypeError):
            missing.append(target_name)
            continue
        try:
            if isinstance(item, Mapping):
                coords = {axis: float(item[axis]) for axis in ("x", "y", "z")}
            else:
                coords = {axis: float(getattr(item, axis)) for axis in ("x", "y", "z")}
        except (KeyError, AttributeError, TypeError, ValueError):
            missing.append(target_name)
            continue
        if not all(math.isfinite(value) for value in coords.values()):
            raise ValueError(f"landmark {target_name} contains a non-finite coordinate")
        record: dict[str, Any] = {
            "id": source_index, "source_index": source_index,
            "name": target_name.strip(), **coords,
            "coordinate_space": coordinate_space.strip(),
        }
        for confidence_key in ("visibility", "presence"):
            value = item.get(confidence_key) if isinstance(item, Mapping) else getattr(item, confidence_key, None)
            if value is not None:
                try:
                    confidence = float(value)
                except (TypeError, ValueError) as exc:
                    raise ValueError(f"landmark {target_name}.{confidence_key} must be numeric") from exc
                if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                    raise ValueError(f"landmark {target_name}.{confidence_key} must be finite and in [0, 1]")
                record[confidence_key] = confidence
        if record:
            mapped.append(record)

    mapped_indices = set(index_to_name).intersection(available_indices)
    return {
        "source_schema": source_schema,
        "coordinate_space": coordinate_space,
        "landmarks": mapped,
        "mapping_report": {
            "configured_landmark_count": len(index_to_name),
            "mapped_landmark_count": len(mapped),
            "missing_landmarks": sorted(set(missing)),
            "unmapped_source_indices": sorted(available_indices - mapped_indices),
            "mapping_complete": not missing,
        },
    }


def mediapipe_pose_33_to_fait(
    landmarks: Sequence[Any] | Mapping[int, Any], *, coordinate_space: str,
) -> dict[str, Any]:
    """Apply the documented MediaPipe Pose 33 index/name mapping."""
    return map_indexed_landmarks(
        landmarks, MEDIAPIPE_POSE_33_INDEX_TO_NAME,
        coordinate_space=coordinate_space, source_schema="mediapipe_pose_33",
    )