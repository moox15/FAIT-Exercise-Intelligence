"""Exercise-specific camera declaration and image-space framing audit.

This does not infer camera orientation. It validates a user-declared view and
checks whether required image landmarks remain inside the recorded frame.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping

SUPPORTED_VIEW_LABELS = {"side", "front", "oblique", "unknown"}


def audit_camera_view(
    frames: Iterable[Mapping[str, Mapping[str, Any]]],
    *,
    declared_view: str,
    allowed_views: Iterable[str],
    required_landmarks: Iterable[str],
    min_visibility: float = 0.5,
    minimum_in_frame_coverage: float = 0.90,
    frame_margin: float = 0.02,
) -> dict[str, Any]:
    """Audit declared view and normalized image-space landmark framing."""
    if declared_view not in SUPPORTED_VIEW_LABELS:
        raise ValueError("declared_view must be side, front, oblique, or unknown")
    allowed = set(allowed_views)
    if not allowed or not allowed.issubset(SUPPORTED_VIEW_LABELS - {"unknown"}):
        raise ValueError("allowed_views must contain supported non-unknown view labels")
    required = tuple(dict.fromkeys(required_landmarks))
    if not required or any(not isinstance(name, str) or not name.strip() for name in required):
        raise ValueError("required_landmarks must contain non-empty names")
    for value, label in (
        (min_visibility, "min_visibility"),
        (minimum_in_frame_coverage, "minimum_in_frame_coverage"),
    ):
        if not math.isfinite(float(value)) or not 0 <= float(value) <= 1:
            raise ValueError(f"{label} must be in [0, 1]")
    if not math.isfinite(float(frame_margin)) or not 0 <= frame_margin < 0.5:
        raise ValueError("frame_margin must be in [0, 0.5)")

    rows = list(frames)
    missing: list[dict[str, Any]] = []
    outside: list[dict[str, Any]] = []
    low_visibility: list[dict[str, Any]] = []
    valid_count = 0
    expected_count = len(rows) * len(required)

    for frame_position, frame in enumerate(rows):
        for name in required:
            point = frame.get(name) if isinstance(frame, Mapping) else None
            if not isinstance(point, Mapping):
                missing.append({"frame_position": frame_position, "landmark": name})
                continue
            try:
                x, y = float(point["x"]), float(point["y"])
            except (KeyError, TypeError, ValueError):
                missing.append({"frame_position": frame_position, "landmark": name})
                continue
            if not math.isfinite(x) or not math.isfinite(y):
                missing.append({"frame_position": frame_position, "landmark": name})
                continue
            if x < frame_margin or x > 1.0 - frame_margin or y < frame_margin or y > 1.0 - frame_margin:
                outside.append({
                    "frame_position": frame_position, "landmark": name,
                    "x": x, "y": y,
                })
                continue
            visibility = point.get("visibility")
            if visibility is None:
                missing.append({"frame_position": frame_position, "landmark": name, "reason": "visibility_missing"})
                continue
            try:
                confidence = float(visibility)
            except (TypeError, ValueError):
                confidence = float("nan")
            if not math.isfinite(confidence) or not 0 <= confidence <= 1:
                missing.append({"frame_position": frame_position, "landmark": name, "reason": "visibility_invalid"})
                continue
            if confidence < min_visibility:
                low_visibility.append({
                    "frame_position": frame_position, "landmark": name,
                    "visibility": confidence,
                })
                continue
            valid_count += 1

    coverage = valid_count / expected_count if expected_count else 0.0
    issues: list[str] = []
    if declared_view == "unknown" or declared_view not in allowed:
        issues.append("declared_camera_view_not_supported")
    if not rows:
        issues.append("no_camera_frames_available")
    if missing:
        issues.append("required_image_landmarks_missing")
    if outside:
        issues.append("required_landmarks_near_or_outside_frame_boundary")
    if low_visibility:
        issues.append("image_landmark_visibility_below_minimum")
    if coverage < minimum_in_frame_coverage:
        issues.append("in_frame_landmark_coverage_below_minimum")

    status = "camera_view_usable_for_review"
    if issues:
        status = "review_required"
    return {
        "audit_version": "0.1",
        "status": status,
        "declared_view": declared_view,
        "allowed_views": sorted(allowed),
        "view_orientation_automatically_verified": False,
        "frame_count": len(rows),
        "required_landmarks": list(required),
        "minimum_visibility": min_visibility,
        "frame_margin": frame_margin,
        "minimum_in_frame_coverage": minimum_in_frame_coverage,
        "in_frame_landmark_coverage": coverage,
        "valid_landmark_observations": valid_count,
        "expected_landmark_observations": expected_count,
        "missing_landmarks": missing,
        "out_of_frame_landmarks": outside,
        "low_visibility_landmarks": low_visibility,
        "issues": issues,
        "limitations": [
            "Camera orientation is user-declared and is not classified by computer vision.",
            "Image-space framing does not prove camera calibration, perspective suitability, or biomechanical validity.",
            "The allowed view list is an operational prototype requirement and must be validated per exercise.",
        ],
    }
