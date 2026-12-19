"""Exercise-specific geometric features; not a form-quality classifier."""
from __future__ import annotations

from typing import Any, Mapping

from .angles import calculate_angle_from_landmarks

SQUAT_ANGLE_TRIPLETS = {
    "left_knee": ("left_hip", "left_knee", "left_ankle"),
    "right_knee": ("right_hip", "right_knee", "right_ankle"),
    "left_hip": ("left_shoulder", "left_hip", "left_knee"),
    "right_hip": ("right_shoulder", "right_hip", "right_knee"),
}


def extract_squat_kinematics(
    landmarks: Mapping[str, Any], *, min_visibility: float = 0.5
) -> dict[str, Any]:
    """Calculate bilateral knee/hip angles from 3D world landmarks.

    Missing/low-confidence inputs yield invalid angles. No ideal-angle thresholds
    or exercise-quality conclusions are applied here.
    """
    results: dict[str, Any] = {}
    for feature, (a, vertex, c) in SQUAT_ANGLE_TRIPLETS.items():
        result = calculate_angle_from_landmarks(
            landmarks, a, vertex, c,
            dimensions=3,
            coordinate_space="mediapipe_world",
            min_visibility=min_visibility,
        )
        results[feature] = result.to_dict()
    valid_count = sum(1 for item in results.values() if item["valid"])
    return {
        "feature_set": "squat_kinematics_v0.1",
        "coordinate_space": "mediapipe_world",
        "valid": valid_count == len(SQUAT_ANGLE_TRIPLETS),
        "valid_angle_count": valid_count,
        "angles": results,
        "assessment_status": "kinematics_only_not_form_assessment",
    }
