"""Kinematic feature utilities."""
from .angles import AngleResult, calculate_joint_angle, calculate_angle_from_landmarks
from .exercise_features import extract_squat_kinematics
from .squat_state_machine import SquatRepCounter
from .biomechanical_features import (
    SquatRepFeatureAccumulator,
    extract_squat_biomechanical_features,
)

__all__ = [
    "AngleResult",
    "calculate_joint_angle",
    "calculate_angle_from_landmarks",
    "extract_squat_kinematics",
    "SquatRepCounter",
    "SquatRepFeatureAccumulator",
    "extract_squat_biomechanical_features",
]
