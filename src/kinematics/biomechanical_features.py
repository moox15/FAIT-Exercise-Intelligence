"""Squat kinematic time-series features and conservative rep summaries.

These are geometric measurements only. They are not form scores, diagnoses,
training recommendations, or calibrated biomechanical ground truth.
"""
from __future__ import annotations

import math
from typing import Any, Mapping

JOINTS = ("left_knee", "right_knee", "left_hip", "right_hip")


def _valid_angle(kinematics: Mapping[str, Any], joint: str) -> float | None:
    angles = kinematics.get("angles", {})
    item = angles.get(joint, {}) if isinstance(angles, Mapping) else {}
    if not isinstance(item, Mapping) or item.get("valid") is not True:
        return None
    value = item.get("value_degrees")
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or not 0.0 <= number <= 180.0:
        return None
    return number


def extract_squat_biomechanical_features(
    kinematics: Mapping[str, Any],
    timestamp_ms: int,
    *,
    previous: Mapping[str, Any] | None = None,
    max_gap_ms: int = 500,
) -> dict[str, Any]:
    """Extract per-frame angles, bilateral differences, and valid finite-difference velocity.

    Velocity is degrees/second and is emitted only when the same joint is valid
    in both records and 0 < dt <= max_gap_ms. No interpolation is performed.
    """
    if max_gap_ms < 1:
        raise ValueError("max_gap_ms must be >= 1")
    try:
        timestamp = int(timestamp_ms)
    except (TypeError, ValueError) as exc:
        raise ValueError("timestamp_ms must be an integer-like value") from exc
    if timestamp < 0:
        raise ValueError("timestamp_ms must be non-negative")

    angles = {joint: _valid_angle(kinematics, joint) for joint in JOINTS}
    velocities: dict[str, dict[str, Any]] = {}
    previous_timestamp = None
    if previous is not None:
        try:
            previous_timestamp = int(previous.get("timestamp_ms"))
        except (TypeError, ValueError):
            previous_timestamp = None
    dt = timestamp - previous_timestamp if previous_timestamp is not None else None
    temporal_ok = dt is not None and 0 < dt <= max_gap_ms

    previous_features = previous.get("features", previous) if isinstance(previous, Mapping) else {}
    previous_angles = previous_features.get("joint_angles_degrees", {}) if isinstance(previous_features, Mapping) else {}
    for joint in JOINTS:
        current = angles[joint]
        old = previous_angles.get(joint) if isinstance(previous_angles, Mapping) else None
        if current is None:
            velocities[joint] = {"value_degrees_per_second": None, "valid": False, "reason": "current_angle_invalid"}
        elif not temporal_ok:
            reason = "no_previous_sample" if previous is None else "invalid_or_excessive_time_delta"
            velocities[joint] = {"value_degrees_per_second": None, "valid": False, "reason": reason}
        elif old is None:
            velocities[joint] = {"value_degrees_per_second": None, "valid": False, "reason": "previous_angle_invalid"}
        else:
            value = (current - float(old)) / (dt / 1000.0)
            velocities[joint] = {"value_degrees_per_second": value, "valid": math.isfinite(value), "reason": None}

    asymmetry = {}
    for side, left, right in (
        ("knee", "left_knee", "right_knee"),
        ("hip", "left_hip", "right_hip"),
    ):
        valid = angles[left] is not None and angles[right] is not None
        asymmetry[side] = {
            "absolute_difference_degrees": abs(angles[left] - angles[right]) if valid else None,
            "valid": valid,
            "reason": None if valid else "both_sides_required",
        }

    return {
        "feature_set": "squat_biomechanical_features_v0.1",
        "timestamp_ms": timestamp,
        "joint_angles_degrees": angles,
        "bilateral_asymmetry": asymmetry,
        "angular_velocity": velocities,
        "assessment_status": "measurement_only_not_form_assessment",
    }


class SquatRepFeatureAccumulator:
    """Aggregate supplied frame features for one explicitly delimited repetition.

    Call start() on a trusted rep-start event, update() for each subsequent
    frame, and finish() only on a trusted rep-completed event. This class does
    not infer repetition boundaries or recover missing phase labels.
    """

    def __init__(self, *, minimum_valid_samples: int = 2):
        if minimum_valid_samples < 2:
            raise ValueError("minimum_valid_samples must be >= 2")
        self.minimum_valid_samples = int(minimum_valid_samples)
        self.start_timestamp_ms: int | None = None
        self.last_timestamp_ms: int | None = None
        self.phase_started_at_ms: int | None = None
        self.current_phase: str | None = None
        self.phase_durations: dict[str, int] = {}
        self.samples: dict[str, list[float]] = {joint: [] for joint in JOINTS}
        self.knee_asymmetry: list[float] = []
        self.hip_asymmetry: list[float] = []
        self.frame_count = 0

    @property
    def is_active(self) -> bool:
        return self.start_timestamp_ms is not None

    def abort(self) -> None:
        """Discard the in-progress repetition and all samples collected for it."""
        self.start_timestamp_ms = None
        self.last_timestamp_ms = None
        self.phase_started_at_ms = None
        self.current_phase = None
        self.phase_durations = {}
        self.samples = {joint: [] for joint in JOINTS}
        self.knee_asymmetry = []
        self.hip_asymmetry = []
        self.frame_count = 0

    def start(self, timestamp_ms: int) -> None:
        timestamp = int(timestamp_ms)
        if timestamp < 0:
            raise ValueError("timestamp_ms must be non-negative")
        self.__init__(minimum_valid_samples=self.minimum_valid_samples)
        self.start_timestamp_ms = timestamp
        self.last_timestamp_ms = None

    def update(self, timestamp_ms: int, phase: str, features: Mapping[str, Any]) -> None:
        if self.start_timestamp_ms is None:
            raise RuntimeError("start() must be called before update()")
        timestamp = int(timestamp_ms)
        if timestamp < self.start_timestamp_ms:
            raise ValueError("sample timestamp cannot precede rep start")
        if self.last_timestamp_ms is not None and timestamp <= self.last_timestamp_ms:
            raise ValueError("timestamps must be strictly increasing within a rep")
        if self.current_phase is None:
            self.current_phase = str(phase)
            self.phase_started_at_ms = timestamp
        elif phase != self.current_phase:
            self.phase_durations[self.current_phase] = (
                self.phase_durations.get(self.current_phase, 0)
                + timestamp - int(self.phase_started_at_ms)
            )
            self.current_phase = str(phase)
            self.phase_started_at_ms = timestamp

        angle_values = features.get("joint_angles_degrees", {})
        for joint in JOINTS:
            value = angle_values.get(joint) if isinstance(angle_values, Mapping) else None
            if value is not None:
                number = float(value)
                if math.isfinite(number) and 0.0 <= number <= 180.0:
                    self.samples[joint].append(number)
        asymmetry = features.get("bilateral_asymmetry", {})
        for key, target in (("knee", self.knee_asymmetry), ("hip", self.hip_asymmetry)):
            item = asymmetry.get(key, {}) if isinstance(asymmetry, Mapping) else {}
            value = item.get("absolute_difference_degrees") if isinstance(item, Mapping) and item.get("valid") else None
            if value is not None and math.isfinite(float(value)):
                target.append(float(value))
        self.frame_count += 1
        self.last_timestamp_ms = timestamp

    def finish(self, timestamp_ms: int) -> dict[str, Any]:
        if self.start_timestamp_ms is None:
            raise RuntimeError("No active repetition")
        timestamp = int(timestamp_ms)
        if self.last_timestamp_ms is None or timestamp < self.last_timestamp_ms:
            raise ValueError("finish timestamp cannot precede the last sample")
        if self.current_phase is not None:
            self.phase_durations[self.current_phase] = (
                self.phase_durations.get(self.current_phase, 0)
                + timestamp - int(self.phase_started_at_ms)
            )
        duration = timestamp - self.start_timestamp_ms

        rom = {}
        for joint, values in self.samples.items():
            valid = len(values) >= self.minimum_valid_samples
            rom[joint] = {
                "range_degrees": max(values) - min(values) if valid else None,
                "valid_sample_count": len(values),
                "valid": valid,
                "reason": None if valid else "insufficient_valid_samples",
            }

        def summary(values: list[float]) -> dict[str, Any]:
            return {
                "mean_absolute_difference_degrees": sum(values) / len(values) if values else None,
                "max_absolute_difference_degrees": max(values) if values else None,
                "valid_sample_count": len(values),
                "valid": bool(values),
            }

        result = {
            "feature_set": "squat_rep_summary_v0.1",
            "duration_ms": duration,
            "duration_seconds": duration / 1000.0,
            "phase_durations_ms": dict(self.phase_durations),
            "range_of_motion": rom,
            "bilateral_asymmetry_summary": {
                "knee": summary(self.knee_asymmetry),
                "hip": summary(self.hip_asymmetry),
            },
            "frame_count": self.frame_count,
            "assessment_status": "measurement_only_not_form_assessment",
            "limitations": [
                "ROM is max-minus-min over valid observed samples, not a clinical range assessment.",
                "Phase durations depend on supplied phase transitions and frame sampling.",
                "No missing values are interpolated; summaries are not coaching recommendations.",
            ],
        }
        self.abort()
        return result
