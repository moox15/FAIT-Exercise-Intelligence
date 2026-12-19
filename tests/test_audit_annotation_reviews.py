import csv

from scripts.audit_annotation_reviews import audit_review_csv


FIELDS = [
    "session_id", "rep_index", "reviewer_a_id", "reviewer_b_id",
    "protocol_version", "clip_quality_a", "clip_quality_b",
    "assessability_a", "assessability_b", "rep_completeness_a",
    "rep_completeness_b", "phase_annotation_status_a",
    "phase_annotation_status_b", "adjudication_status",
    "observable_notes", "uncertainty_reason", "adjudication_notes",
]


def review_row(**overrides):
    row = {
        "session_id": "session_pseudo_01", "rep_index": "1",
        "reviewer_a_id": "reviewer_a", "reviewer_b_id": "reviewer_b",
        "protocol_version": "squat-review-v0.1",
        "clip_quality_a": "usable", "clip_quality_b": "usable",
        "assessability_a": "assessable", "assessability_b": "assessable",
        "rep_completeness_a": "complete", "rep_completeness_b": "complete",
        "phase_annotation_status_a": "complete",
        "phase_annotation_status_b": "complete",
        "adjudication_status": "not_required",
        "observable_notes": "Both reviewers could observe the full repetition.",
        "uncertainty_reason": "", "adjudication_notes": "",
    }
    row.update(overrides)
    return row


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def test_two_reviewer_complete_record_is_workflow_complete(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row()])
    report = audit_review_csv(path)
    assert report["status"] == "review_workflow_complete"
    assert report["ground_truth_approved"] is False


def test_reviewer_disagreement_requires_adjudication(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(
        rep_completeness_b="partial",
        uncertainty_reason="End position partly occluded",
    )])
    report = audit_review_csv(path)
    assert report["status"] == "review_required"
    assert report["unresolved_adjudication_rep_indexes"] == [1]


def test_resolved_disagreement_requires_adjudication_notes(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(
        rep_completeness_b="partial",
        adjudication_status="resolved",
        uncertainty_reason="End position partly occluded",
    )])
    report = audit_review_csv(path)
    assert report["status"] == "error"
    assert any("adjudication_notes" in error for error in report["errors"])


def test_resolved_disagreement_with_notes_is_workflow_complete(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(
        rep_completeness_b="partial",
        adjudication_status="resolved",
        uncertainty_reason="End position partly occluded",
        adjudication_notes="Reviewed original clip; boundary marked unclear and excluded.",
    )])
    report = audit_review_csv(path)
    assert report["status"] == "review_workflow_complete"
    assert report["reviewer_disagreement_count"] == 1


def test_uncertain_review_requires_reason(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(assessability_a="partially_assessable")])
    report = audit_review_csv(path)
    assert report["status"] == "error"
    assert any("uncertainty_reason" in error for error in report["errors"])


def test_same_reviewer_cannot_fill_both_independent_reviews(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(reviewer_b_id="reviewer_a")])
    report = audit_review_csv(path)
    assert any("distinct IDs" in error for error in report["errors"])


def test_duplicate_rep_index_is_error(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(), review_row()])
    report = audit_review_csv(path)
    assert any("duplicate rep_index" in error for error in report["errors"])


def test_pending_adjudication_is_reported(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row(adjudication_status="pending")])
    report = audit_review_csv(path)
    assert report["status"] == "review_required"
    assert report["unresolved_adjudication_rep_indexes"] == [1]


def test_complete_status_never_approves_ground_truth(tmp_path):
    path = tmp_path / "review.csv"
    write_csv(path, [review_row()])
    report = audit_review_csv(path)
    assert report["ground_truth_approved"] is False
