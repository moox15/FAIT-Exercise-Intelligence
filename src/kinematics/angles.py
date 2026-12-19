"""Robust geometric joint-angle calculations.

Angles are geometric estimates, not clinical or universal movement targets.
For 2D image coordinates, perspective and camera viewpoint can distort values.
"""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Mapping, Sequence, Any

@dataclass(frozen=True)
class AngleResult:
    value_degrees: float | None
    valid: bool
    reason: str | None
    coordinate_space: str
    dimensions: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "value_degrees": self.value_degrees, "valid": self.valid,
            "reason": self.reason, "unit": "degree",
            "coordinate_space": self.coordinate_space, "dimensions": self.dimensions,
        }

def _coordinates(point: Sequence[float] | Mapping[str, Any], dimensions: int):
    keys = ("x", "y", "z")[:dimensions]
    try:
        values = tuple(float(point[key]) for key in keys) if isinstance(point, Mapping) else tuple(float(point[i]) for i in range(dimensions))
    except (KeyError, TypeError, ValueError, IndexError):
        return None
    return values if all(math.isfinite(v) for v in values) else None

def _confidence_ok(point, minimum):
    if minimum is None or not isinstance(point, Mapping):
        return True
    for key in ("visibility", "presence"):
        if key in point and point[key] is not None:
            try:
                value = float(point[key])
            except (TypeError, ValueError):
                return False
            if not math.isfinite(value) or not 0.0 <= value <= 1.0 or value < minimum:
                return False
    return True

def calculate_joint_angle(point_a, vertex, point_c, *, dimensions=3,
                          coordinate_space="world", min_visibility=None,
                          epsilon=1e-9) -> AngleResult:
    """Calculate inner angle A-vertex-C in degrees."""
    if dimensions not in (2, 3):
        raise ValueError("dimensions must be 2 or 3")
    if min_visibility is not None and not 0.0 <= min_visibility <= 1.0:
        raise ValueError("min_visibility must be between 0 and 1")
    if epsilon <= 0 or not math.isfinite(epsilon):
        raise ValueError("epsilon must be a finite positive number")
    for point in (point_a, vertex, point_c):
        if not _confidence_ok(point, min_visibility):
            return AngleResult(None, False, "low_landmark_confidence", coordinate_space, dimensions)
    a, b, c = (_coordinates(p, dimensions) for p in (point_a, vertex, point_c))
    if a is None or b is None or c is None:
        return AngleResult(None, False, "missing_or_non_finite_coordinates", coordinate_space, dimensions)
    ba = tuple(a[i] - b[i] for i in range(dimensions))
    bc = tuple(c[i] - b[i] for i in range(dimensions))
    norm_a = math.sqrt(sum(v * v for v in ba))
    norm_c = math.sqrt(sum(v * v for v in bc))
    if norm_a <= epsilon or norm_c <= epsilon:
        return AngleResult(None, False, "zero_length_segment", coordinate_space, dimensions)
    cosine = sum(ba[i] * bc[i] for i in range(dimensions)) / (norm_a * norm_c)
    angle = math.degrees(math.acos(max(-1.0, min(1.0, cosine))))
    return AngleResult(angle, True, None, coordinate_space, dimensions)

def calculate_angle_from_landmarks(landmarks, point_a_name, vertex_name, point_c_name, **kwargs):
    """Calculate an angle by landmark names; missing names yield invalid output."""
    coordinate_space = kwargs.get("coordinate_space", "world")
    dimensions = kwargs.get("dimensions", 3)
    try:
        a, b, c = landmarks[point_a_name], landmarks[vertex_name], landmarks[point_c_name]
    except (KeyError, TypeError):
        return AngleResult(None, False, "required_landmark_missing", coordinate_space, dimensions)
    return calculate_joint_angle(a, b, c, **kwargs)
