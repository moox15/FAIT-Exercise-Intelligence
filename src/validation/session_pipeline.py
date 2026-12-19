"""Consolidated session data-quality gate for pose and camera audits.

This module combines engineering quality checks only. It does not validate
exercise form, establish biomechanical correctness, or replace the safety gate.
"""
from __future__ import annotations

from typing import Any, Mapping

TEMPORAL_USABLE = "stream_usable_for_measurements"
CAMERA_USABLE = "camera_view_usable_for_review"


def build_session_validation_report(
    temporal_report: Mapping[str, Any],
    camera_report: Mapping[str, Any],
) -> dict[str, Any]:
    """Combine temporal and camera audits into one conservative decision.

    Measurements are displayable only when both component audits explicitly
    return their expected usable status. Missing, unknown, or malformed status
    values fail closed. Safety remains a separate, authoritative control.
    """
    if not isinstance(temporal_report, Mapping):
        raise TypeError("temporal_report must be a mapping")
    if not isinstance(camera_report, Mapping):
        raise TypeError("camera_report must be a mapping")

    temporal_status = temporal_report.get("status")
    camera_status = camera_report.get("status")
    temporal_issues = temporal_report.get("issues", [])
    camera_issues = camera_report.get("issues", [])
    if not isinstance(temporal_issues, list) or not all(isinstance(x, str) for x in temporal_issues):
        raise ValueError("temporal_report issues must be a list of strings")
    if not isinstance(camera_issues, list) or not all(isinstance(x, str) for x in camera_issues):
        raise ValueError("camera_report issues must be a list of strings")

    issues = [
        {"component": "temporal", "code": code}
        for code in temporal_issues
    ] + [
        {"component": "camera", "code": code}
        for code in camera_issues
    ]
    if temporal_status == "insufficient_data":
        decision = "insufficient_data"
    elif temporal_status == TEMPORAL_USABLE and camera_status == CAMERA_USABLE:
        decision = "data_quality_usable_for_measurements"
    else:
        decision = "review_required"

    allowed = decision == "data_quality_usable_for_measurements"
    limitations = [
        "This decision combines data-quality checks only; it is not scientific or biomechanical validation.",
        "Camera orientation is user-declared and is not automatically verified.",
        "A usable result does not establish correct or safe exercise technique.",
        "The independent safety gate remains authoritative and is not replaced by this report.",
        "Automated form verdicts and corrective coaching remain disabled.",
    ]
    return {
        "pipeline_version": "0.1",
        "status": decision,
        "measurements_display_allowed": allowed,
        "automated_form_assessment_permitted": False,
        "safety_gate_replaced": False,
        "components": {
            "temporal": {"status": temporal_status},
            "camera": {"status": camera_status},
        },
        "issues": issues,
        "issue_count": len(issues),
        "limitations": limitations,
    }
