"""Evidence and release gate for exercise-specific movement indicators.

This module determines whether an indicator is eligible for human review.
It never labels a movement as correct/incorrect and never replaces FAIT safety.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping


@dataclass(frozen=True)
class IndicatorDefinition:
    indicator_id: str
    definition_version: str
    status: str
    supported_views: tuple[str, ...]
    required_features: tuple[str, ...]
    minimum_valid_samples: int
    rationale_reference: str | None
    protocol_version: str | None
    expert_reviewed: bool
    validation_report_id: str | None


@dataclass(frozen=True)
class AssessmentContext:
    camera_view: str
    observed_features: Mapping[str, Any]
    valid_sample_counts: Mapping[str, int]
    safety_decision: str = "allow"
    evidence_record_ids: tuple[str, ...] = ()


def evaluate_indicator_eligibility(
    definition: IndicatorDefinition,
    context: AssessmentContext,
) -> dict[str, Any]:
    """Return a conservative eligibility decision, never a form-quality verdict."""
    blockers: list[str] = []

    if definition.status != "validated":
        blockers.append("indicator_not_validated")
    if not definition.expert_reviewed:
        blockers.append("expert_review_missing")
    if not definition.rationale_reference:
        blockers.append("rationale_reference_missing")
    if not definition.protocol_version:
        blockers.append("annotation_protocol_missing")
    if not definition.validation_report_id:
        blockers.append("validation_report_missing")
    if context.camera_view not in definition.supported_views:
        blockers.append("unsupported_camera_view")

    for feature in definition.required_features:
        value = context.observed_features.get(feature)
        if value is None:
            blockers.append(f"required_feature_missing:{feature}")
            continue
        try:
            count = int(context.valid_sample_counts.get(feature, 0))
        except (TypeError, ValueError):
            count = 0
        if count < definition.minimum_valid_samples:
            blockers.append(f"insufficient_valid_samples:{feature}")

    # Safety is authoritative and this function must never downgrade it.
    if context.safety_decision in {"block", "caution"}:
        blockers.append(f"safety_gate_{context.safety_decision}")
    elif context.safety_decision != "allow":
        blockers.append("safety_gate_decision_unknown")

    if not context.evidence_record_ids:
        blockers.append("evidence_provenance_missing")

    eligible = not blockers
    return {
        "indicator_id": definition.indicator_id,
        "definition_version": definition.definition_version,
        "decision": "eligible_for_human_review" if eligible else "cannot_assess",
        "blockers": blockers,
        "assessment_status": "eligibility_only_not_form_assessment",
        "automated_feedback_permitted": False,
        "safety_decision": context.safety_decision,
    }


def evaluate_exercise_indicators(
    definitions: list[IndicatorDefinition],
    context: AssessmentContext,
) -> dict[str, Any]:
    """Evaluate each indicator independently; no aggregate exercise score."""
    results = [
        evaluate_indicator_eligibility(definition, context)
        for definition in definitions
    ]
    return {
        "schema_version": "movement_quality_eligibility_v0.1",
        "exercise_assessment": "not_assessed",
        "indicator_results": results,
        "aggregate_score": None,
        "automated_feedback_permitted": False,
        "safety_decision": context.safety_decision,
        "policy": "evidence_before_feedback",
    }
