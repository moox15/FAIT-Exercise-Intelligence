"""Descriptive temporal and landmark-coverage audit for canonical pose streams.

This module reports observable data-quality conditions. It does not repair,
interpolate, resample, or certify suitability for a particular exercise.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping

CANONICAL_SCHEMA = "fait_pose_frame_v1"


def _positive_number(value: float | None, name: str) -> float | None:
    if value is None:
        return None
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise ValueError(f"{name} must be a finite positive number")
    return number


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def audit_pose_stream(
    records: Iterable[Mapping[str, Any]],
    *,
    expected_fps: float | None = None,
    fps_tolerance_ratio: float = 0.20,
    max_gap_ms: float | None = None,
    expected_landmarks: Iterable[str] | None = None,
    minimum_landmark_coverage: float | None = None,
    min_visibility: float | None = None,
    require_visibility: bool = False,
    min_presence: float | None = None,
    require_presence: bool = False,
) -> dict[str, Any]:
    """Audit ordering, frame-index gaps, cadence, pose availability and coverage.

    FPS and coverage thresholds are optional and must be supplied explicitly.
    Without expected_fps, cadence variation is descriptive only; no constant
    frame-rate assumption is made.
    """
    expected_fps = _positive_number(expected_fps, "expected_fps")
    max_gap_ms = _positive_number(max_gap_ms, "max_gap_ms")
    if not math.isfinite(float(fps_tolerance_ratio)) or fps_tolerance_ratio < 0:
        raise ValueError("fps_tolerance_ratio must be finite and non-negative")
    if minimum_landmark_coverage is not None:
        minimum_landmark_coverage = float(minimum_landmark_coverage)
        if not math.isfinite(minimum_landmark_coverage) or not 0 <= minimum_landmark_coverage <= 1:
            raise ValueError("minimum_landmark_coverage must be in [0, 1]")
    for value, name in ((min_visibility, "min_visibility"), (min_presence, "min_presence")):
        if value is not None and (not math.isfinite(float(value)) or not 0 <= float(value) <= 1):
            raise ValueError(f"{name} must be in [0, 1]")
    if require_visibility and min_visibility is None:
        raise ValueError("require_visibility needs min_visibility")
    if require_presence and min_presence is None:
        raise ValueError("require_presence needs min_presence")
    if (min_visibility is not None or min_presence is not None) and expected_landmarks is None:
        raise ValueError("confidence checks require expected_landmarks")

    rows = list(records)
    if not rows:
        return {
            "audit_version": "0.1", "schema": CANONICAL_SCHEMA,
            "status": "insufficient_data", "record_count": 0,
            "issues": ["empty_stream"], "limitations": [
                "No records were available for temporal assessment."
            ],
        }

    previous_frame = None
    previous_time = None
    frame_gaps: list[dict[str, int]] = []
    intervals: list[float] = []
    duplicate_or_reverse: list[int] = []
    pose_missing_indices: list[int] = []
    landmark_counts: list[int] = []
    coverage_values: list[float] = []
    visibility_coverage: list[float] = []
    presence_coverage: list[float] = []
    low_visibility: list[dict[str, Any]] = []
    missing_visibility: list[dict[str, Any]] = []
    low_presence: list[dict[str, Any]] = []
    missing_presence: list[dict[str, Any]] = []
    expected_names = set(expected_landmarks) if expected_landmarks is not None else None

    for position, row in enumerate(rows):
        if row.get("schema") != CANONICAL_SCHEMA:
            raise ValueError(f"record {position} does not use {CANONICAL_SCHEMA}")
        frame_index = row.get("frame_index")
        timestamp_ms = row.get("timestamp_ms")
        if isinstance(frame_index, bool) or not isinstance(frame_index, int) or frame_index < 0:
            raise ValueError(f"record {position} has invalid frame_index")
        if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, (int, float)) or not math.isfinite(float(timestamp_ms)) or timestamp_ms < 0:
            raise ValueError(f"record {position} has invalid timestamp_ms")
        if previous_frame is not None:
            if frame_index <= previous_frame or timestamp_ms <= previous_time:
                duplicate_or_reverse.append(position)
            if frame_index > previous_frame + 1:
                frame_gaps.append({
                    "after_frame_index": previous_frame,
                    "before_frame_index": frame_index,
                    "missing_frame_indices": frame_index - previous_frame - 1,
                })
            if timestamp_ms > previous_time:
                intervals.append(float(timestamp_ms - previous_time))
        previous_frame, previous_time = frame_index, timestamp_ms

        detected = row.get("pose_detected")
        if not isinstance(detected, bool):
            raise ValueError(f"record {position} has invalid pose_detected")
        landmarks = row.get("landmarks")
        if not isinstance(landmarks, list):
            raise ValueError(f"record {position} landmarks must be a list")
        if detected and not landmarks:
            raise ValueError(f"record {position} has pose_detected=true but no landmarks")
        if not detected and landmarks:
            raise ValueError(f"record {position} has pose_detected=false but landmarks")
        if not detected:
            pose_missing_indices.append(frame_index)
        by_name = {
            item.get("name"): item for item in landmarks
            if isinstance(item, Mapping) and isinstance(item.get("name"), str)
        }
        names = set(by_name)
        landmark_counts.append(len(names))
        if expected_names is not None:
            coverage_values.append(len(expected_names.intersection(names)) / len(expected_names) if expected_names else 1.0)
            if min_visibility is not None:
                valid_visibility = 0
                for name in expected_names:
                    point = by_name.get(name)
                    value = point.get("visibility") if isinstance(point, Mapping) else None
                    if value is None:
                        if require_visibility:
                            missing_visibility.append({"record_position": position, "frame_index": frame_index, "landmark": name})
                        continue
                    try:
                        confidence = float(value)
                    except (TypeError, ValueError):
                        confidence = float("nan")
                    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                        missing_visibility.append({"record_position": position, "frame_index": frame_index, "landmark": name})
                    elif confidence < min_visibility:
                        low_visibility.append({"record_position": position, "frame_index": frame_index, "landmark": name, "value": confidence})
                    else:
                        valid_visibility += 1
                visibility_coverage.append(valid_visibility / len(expected_names) if expected_names else 1.0)
            if min_presence is not None:
                valid_presence = 0
                for name in expected_names:
                    point = by_name.get(name)
                    value = point.get("presence") if isinstance(point, Mapping) else None
                    if value is None:
                        if require_presence:
                            missing_presence.append({"record_position": position, "frame_index": frame_index, "landmark": name})
                        continue
                    try:
                        confidence = float(value)
                    except (TypeError, ValueError):
                        confidence = float("nan")
                    if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                        missing_presence.append({"record_position": position, "frame_index": frame_index, "landmark": name})
                    elif confidence < min_presence:
                        low_presence.append({"record_position": position, "frame_index": frame_index, "landmark": name, "value": confidence})
                    else:
                        valid_presence += 1
                presence_coverage.append(valid_presence / len(expected_names) if expected_names else 1.0)

    median_interval = _percentile(intervals, 0.5)
    mean_interval = sum(intervals) / len(intervals) if intervals else None
    std_interval = (sum((value - mean_interval) ** 2 for value in intervals) / len(intervals)) ** 0.5 if intervals and mean_interval else None
    cv = std_interval / mean_interval if std_interval is not None and mean_interval else None
    p95_interval = _percentile(intervals, 0.95)
    expected_interval = 1000.0 / expected_fps if expected_fps else None
    fps_deviation_positions = []
    if expected_interval is not None:
        for index, interval in enumerate(intervals):
            if abs(interval - expected_interval) / expected_interval > fps_tolerance_ratio:
                fps_deviation_positions.append(index + 1)

    long_gap_positions = [
        index + 1 for index, interval in enumerate(intervals)
        if max_gap_ms is not None and interval > max_gap_ms
    ]
    mean_coverage = sum(coverage_values) / len(coverage_values) if coverage_values else None
    mean_visibility_coverage = sum(visibility_coverage) / len(visibility_coverage) if visibility_coverage else None
    mean_presence_coverage = sum(presence_coverage) / len(presence_coverage) if presence_coverage else None
    issues: list[str] = []
    if len(rows) < 2:
        issues.append("fewer_than_two_frames")
    if frame_gaps:
        issues.append("frame_index_gaps_observed")
    if duplicate_or_reverse:
        issues.append("non_monotonic_order")
    if pose_missing_indices:
        issues.append("pose_not_detected_in_some_frames")
    if long_gap_positions:
        issues.append("timestamp_gap_exceeds_configured_limit")
    if fps_deviation_positions:
        issues.append("cadence_deviates_from_configured_fps")
    if minimum_landmark_coverage is not None and mean_coverage is not None and mean_coverage < minimum_landmark_coverage:
        issues.append("mean_landmark_coverage_below_configured_minimum")
    if low_visibility:
        issues.append("landmark_visibility_below_configured_minimum")
    if missing_visibility:
        issues.append("required_landmark_visibility_missing")
    if low_presence:
        issues.append("landmark_presence_below_configured_minimum")
    if missing_presence:
        issues.append("required_landmark_presence_missing")

    status = "stream_usable_for_measurements"
    if len(rows) < 2:
        status = "insufficient_data"
    elif issues:
        status = "review_required"

    limitations = [
        "Observed timestamp gaps do not prove dropped source frames.",
        "No interpolation, resampling, smoothing, or coordinate transformation was performed.",
        "A usable stream status is a data-quality screen only, not exercise-specific or biomechanical validation.",
    ]
    if expected_fps is None:
        limitations.append("Expected FPS was not supplied; cadence variation is descriptive and no constant-FPS assumption was applied.")
    else:
        limitations.append("FPS deviation is assessed against the caller-supplied expected FPS and tolerance only.")
    if expected_names is None:
        limitations.append("Landmark coverage is counted from names present; completeness against an expected skeleton was not assessed.")

    return {
        "audit_version": "0.1",
        "schema": CANONICAL_SCHEMA,
        "status": status,
        "record_count": len(rows),
        "frame_index_range": [rows[0]["frame_index"], rows[-1]["frame_index"]],
        "timestamp_range_ms": [rows[0]["timestamp_ms"], rows[-1]["timestamp_ms"]],
        "pose_missing_frame_count": len(pose_missing_indices),
        "pose_missing_frame_indices": pose_missing_indices,
        "frame_index_gap_count": len(frame_gaps),
        "frame_index_gaps": frame_gaps,
        "non_monotonic_record_positions": duplicate_or_reverse,
        "timestamp_interval_ms": {
            "count": len(intervals),
            "median": median_interval,
            "p95": p95_interval,
            "coefficient_of_variation": cv,
            "max_configured_gap_ms": max_gap_ms,
            "long_gap_record_positions": long_gap_positions,
        },
        "configured_fps_check": {
            "expected_fps": expected_fps,
            "tolerance_ratio": fps_tolerance_ratio if expected_fps is not None else None,
            "expected_interval_ms": expected_interval,
            "deviation_record_positions": fps_deviation_positions,
        },
        "landmark_coverage": {
            "expected_landmark_count": len(expected_names) if expected_names is not None else None,
            "mean_ratio": mean_coverage,
            "minimum_ratio": min(coverage_values) if coverage_values else None,
            "minimum_configured_ratio": minimum_landmark_coverage,
            "mean_landmarks_per_frame": sum(landmark_counts) / len(landmark_counts),
        },
        "confidence_quality": {
            "visibility": {
                "minimum_configured": min_visibility,
                "required": require_visibility,
                "mean_coverage_ratio": mean_visibility_coverage,
                "low_confidence_count": len(low_visibility),
                "low_confidence_observations": low_visibility,
                "missing_count": len(missing_visibility),
                "missing_observations": missing_visibility,
            },
            "presence": {
                "minimum_configured": min_presence,
                "required": require_presence,
                "mean_coverage_ratio": mean_presence_coverage,
                "low_confidence_count": len(low_presence),
                "low_confidence_observations": low_presence,
                "missing_count": len(missing_presence),
                "missing_observations": missing_presence,
            },
        },
        "issues": issues,
        "limitations": limitations,
    }


def make_temporal_quality_record(
    frame_index: int,
    timestamp_ms: int,
    landmarks: Mapping[str, Mapping[str, Any]],
    *,
    pose_available: bool,
) -> dict[str, Any]:
    """Build the minimal canonical record used by the in-app quality gate.

    The supplied landmarks must already be named and expressed in the same
    coordinate source used by downstream measurements. No points are inferred.
    """
    if isinstance(frame_index, bool) or not isinstance(frame_index, int) or frame_index < 0:
        raise ValueError("frame_index must be a non-negative integer")
    if isinstance(timestamp_ms, bool) or not isinstance(timestamp_ms, int) or timestamp_ms < 0:
        raise ValueError("timestamp_ms must be a non-negative integer")
    if not isinstance(pose_available, bool):
        raise ValueError("pose_available must be boolean")
    if not isinstance(landmarks, Mapping):
        raise ValueError("landmarks must be a mapping of stable names to coordinates")
    points = []
    if pose_available:
        for name, values in landmarks.items():
            if not isinstance(name, str) or not name.strip() or not isinstance(values, Mapping):
                raise ValueError("each landmark must have a stable name and coordinate mapping")
            point = {"name": name.strip()}
            for axis in ("x", "y", "z"):
                if axis not in values:
                    raise ValueError(f"landmark {name} is missing {axis}")
                coordinate = float(values[axis])
                if not math.isfinite(coordinate):
                    raise ValueError(f"landmark {name}.{axis} must be finite")
                point[axis] = coordinate
            for confidence_key in ("visibility", "presence"):
                if values.get(confidence_key) is not None:
                    confidence = float(values[confidence_key])
                    if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
                        raise ValueError(f"landmark {name}.{confidence_key} must be finite and in [0, 1]")
                    point[confidence_key] = confidence
            points.append(point)
        if not points:
            raise ValueError("pose_available requires at least one named landmark")
    elif landmarks:
        raise ValueError("landmarks must be empty when pose_available is false")
    return {
        "schema": CANONICAL_SCHEMA,
        "frame_index": frame_index,
        "timestamp_ms": timestamp_ms,
        "pose_detected": pose_available,
        "landmarks": points,
    }
