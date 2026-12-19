"""Human-reviewed squat annotations and conservative training eligibility gate."""
from __future__ import annotations

from typing import Any, Mapping

VALID_LABELS = {"correct", "needs_correction", "cannot_assess"}
VALID_REVIEW_STATES = {"pending", "adjudicated"}


def audit_rep_annotation(record: Mapping[str, Any]) -> dict[str, Any]:
    """Audit provenance and review completeness; never infer the label itself."""
    blockers: list[str] = []
    if record.get("exercise_id") != "bodyweight_squat":
        blockers.append("unsupported_exercise")
    if not record.get("session_id") or not record.get("rep_index"):
        blockers.append("session_or_rep_identity_missing")
    if not record.get("participant_id"):
        blockers.append("pseudonymous_participant_id_missing")
    if record.get("split") not in {"train", "validation", "test"}:
        blockers.append("invalid_participant_split")
    if not record.get("protocol_version"):
        blockers.append("protocol_version_missing")
    try:
        rep_start = int(record.get("rep_start_timestamp_ms"))
        rep_end = int(record.get("rep_end_timestamp_ms"))
        if rep_start < 0 or rep_end <= rep_start:
            raise ValueError
    except (TypeError, ValueError):
        blockers.append("invalid_rep_time_bounds")
        rep_start = rep_end = None
    if record.get("review_state") not in VALID_REVIEW_STATES:
        blockers.append("invalid_review_state")

    reviewer_a = record.get("reviewer_a")
    reviewer_b = record.get("reviewer_b")
    if not isinstance(reviewer_a, Mapping) or not reviewer_a.get("reviewer_id"):
        blockers.append("reviewer_a_missing")
    if not isinstance(reviewer_b, Mapping) or not reviewer_b.get("reviewer_id"):
        blockers.append("reviewer_b_missing")
    if (isinstance(reviewer_a, Mapping) and isinstance(reviewer_b, Mapping)
            and reviewer_a.get("reviewer_id") == reviewer_b.get("reviewer_id")):
        blockers.append("reviewers_not_independent")

    labels = []
    for key in ("reviewer_a", "reviewer_b"):
        reviewer = record.get(key)
        label = reviewer.get("label") if isinstance(reviewer, Mapping) else None
        if label not in VALID_LABELS:
            blockers.append(f"{key}_invalid_label")
        else:
            labels.append(label)

    if not record.get("adjudicator_id"):
        blockers.append("adjudicator_missing")
    if record.get("review_state") != "adjudicated":
        blockers.append("not_adjudicated")
    if record.get("adjudicated_label") not in VALID_LABELS:
        blockers.append("adjudicated_label_missing_or_invalid")
    elif record.get("adjudicated_label") == "cannot_assess":
        blockers.append("cannot_assess_is_not_a_binary_training_class")
    if not record.get("adjudication_note"):
        blockers.append("adjudication_note_missing")
    if not record.get("evidence"):
        blockers.append("evidence_provenance_missing")
    else:
        for index, item in enumerate(record["evidence"]):
            if not isinstance(item, Mapping) or not (
                item.get("frame_index") is not None or item.get("timestamp_ms") is not None
            ):
                blockers.append(f"evidence_{index}_timestamp_missing")
            elif rep_start is not None and rep_end is not None and item.get("timestamp_ms") is not None:
                try:
                    evidence_ms = int(item["timestamp_ms"])
                    if not rep_start <= evidence_ms <= rep_end:
                        blockers.append(f"evidence_{index}_outside_rep_bounds")
                except (TypeError, ValueError):
                    blockers.append(f"evidence_{index}_invalid_timestamp")
    if record.get("clip_quality") != "assessable":
        blockers.append("clip_not_confirmed_assessable")
    if record.get("consent_for_research") is not True:
        blockers.append("research_consent_missing")
    if record.get("uncertainty_reason"):
        blockers.append("uncertainty_requires_exclusion_or_review")

    eligible = not blockers
    return {
        "session_id": record.get("session_id"),
        "rep_index": record.get("rep_index"),
        "adjudicated_label": record.get("adjudicated_label") if eligible else None,
        "training_eligible": eligible,
        "blockers": blockers,
        "policy": "human_adjudication_required_no_auto_labels",
    }
