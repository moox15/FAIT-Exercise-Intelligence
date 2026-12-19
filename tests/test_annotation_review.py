from src.dataset.annotation_review import audit_rep_annotation


def valid_record():
    return {
        "session_id": "session_pseudo_001",
        "participant_id": "participant_pseudo_001",
        "split": "train",
        "exercise_id": "bodyweight_squat",
        "rep_index": 1,
        "rep_start_timestamp_ms": 1000,
        "rep_end_timestamp_ms": 2500,
        "protocol_version": "squat_form_v0.1-draft",
        "clip_quality": "assessable",
        "consent_for_research": True,
        "review_state": "adjudicated",
        "reviewer_a": {"reviewer_id": "reviewer_a", "label": "correct"},
        "reviewer_b": {"reviewer_id": "reviewer_b", "label": "needs_correction"},
        "adjudicator_id": "adjudicator_1",
        "adjudicated_label": "needs_correction",
        "adjudication_note": "Disagreement resolved against the written protocol.",
        "evidence": [{"frame_index": 42, "timestamp_ms": 1680, "indicator_id": "candidate_knee_path"}],
    }


def test_adjudicated_record_can_pass_metadata_gate():
    result = audit_rep_annotation(valid_record())
    assert result["training_eligible"] is True
    assert result["adjudicated_label"] == "needs_correction"
    assert result["blockers"] == []


def test_unreviewed_or_unconsented_record_is_not_training_eligible():
    record = valid_record()
    record["review_state"] = "pending"
    record["consent_for_research"] = False
    result = audit_rep_annotation(record)
    assert result["training_eligible"] is False
    assert result["adjudicated_label"] is None
    assert "not_adjudicated" in result["blockers"]
    assert "research_consent_missing" in result["blockers"]


def test_same_person_cannot_be_two_independent_reviewers():
    record = valid_record()
    record["reviewer_b"]["reviewer_id"] = record["reviewer_a"]["reviewer_id"]
    result = audit_rep_annotation(record)
    assert result["training_eligible"] is False
    assert "reviewers_not_independent" in result["blockers"]


def test_ambiguous_evidence_is_not_promoted_to_ground_truth():
    record = valid_record()
    record["uncertainty_reason"] = "ankle occluded at key frame"
    result = audit_rep_annotation(record)
    assert result["training_eligible"] is False
    assert result["adjudicated_label"] is None
