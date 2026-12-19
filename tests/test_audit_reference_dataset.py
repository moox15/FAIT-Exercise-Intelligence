import csv
import json

from scripts.audit_reference_dataset import validate_reference_dataset

MANIFEST_FIELDS = [
    "session_id", "participant_id", "split", "predictions_path",
    "reviewer_a_path", "reviewer_b_path", "review_summary_path",
    "review_qc_report_path", "ground_truth_path", "protocol_version",
    "consent_status", "license_status", "dataset_owner_approval",
    "approval_reference",
]
REVIEW_FIELDS = [
    "session_id", "rep_index", "reviewer_a_id", "reviewer_b_id", "protocol_version",
    "clip_quality_a", "clip_quality_b", "assessability_a", "assessability_b",
    "rep_completeness_a", "rep_completeness_b", "phase_annotation_status_a",
    "phase_annotation_status_b", "adjudication_status", "observable_notes",
    "uncertainty_reason", "adjudication_notes",
]


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def build_session(tmp_path, sid="s1", participant="p1", split="train", approval="approved"):
    (tmp_path / "pred.jsonl").write_text('{"type":"pose"}\n', encoding="utf-8")
    for name in ("a.csv", "b.csv", "truth.csv"):
        write_csv(tmp_path / name, ["rep_completion_timestamp_ms"], [{"rep_completion_timestamp_ms": "1000"}])
    review = {
        "session_id": sid, "rep_index": "1", "reviewer_a_id": "ra", "reviewer_b_id": "rb",
        "protocol_version": "squat-review-v0.1", "clip_quality_a": "usable",
        "clip_quality_b": "usable", "assessability_a": "assessable",
        "assessability_b": "assessable", "rep_completeness_a": "complete",
        "rep_completeness_b": "complete", "phase_annotation_status_a": "complete",
        "phase_annotation_status_b": "complete", "adjudication_status": "not_required",
        "observable_notes": "Visible full repetition", "uncertainty_reason": "", "adjudication_notes": "",
    }
    write_csv(tmp_path / "review.csv", REVIEW_FIELDS, [review])
    qc = {
        "session_id": sid, "status": "review_workflow_complete", "errors": [],
        "warnings": [], "ground_truth_approved": False,
    }
    (tmp_path / "qc.json").write_text(json.dumps(qc), encoding="utf-8")
    row = {
        "session_id": sid, "participant_id": participant, "split": split,
        "predictions_path": "pred.jsonl", "reviewer_a_path": "a.csv",
        "reviewer_b_path": "b.csv", "review_summary_path": "review.csv",
        "review_qc_report_path": "qc.json", "ground_truth_path": "truth.csv",
        "protocol_version": "squat-review-v0.1", "consent_status": "documented",
        "license_status": "cleared", "dataset_owner_approval": approval,
        "approval_reference": "approval-record-001" if approval == "approved" else "",
    }
    return row


def write_manifest(path, rows):
    write_csv(path, MANIFEST_FIELDS, rows)


def test_human_approved_complete_session_is_ready(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [build_session(tmp_path)])
    report = validate_reference_dataset(path)
    assert report["status"] == "ready_for_evaluation"
    assert report["sessions"][0]["automated_ground_truth_approval"] is False


def test_pending_owner_approval_is_not_ready(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [build_session(tmp_path, approval="pending")])
    report = validate_reference_dataset(path)
    assert report["status"] == "pending_human_approval"


def test_approval_without_reference_is_blocked(tmp_path):
    path = tmp_path / "manifest.csv"
    row = build_session(tmp_path)
    row["approval_reference"] = ""
    write_manifest(path, [row])
    assert validate_reference_dataset(path)["status"] == "blocked"


def test_missing_linked_file_is_blocked(tmp_path):
    path = tmp_path / "manifest.csv"
    row = build_session(tmp_path)
    row["reviewer_b_path"] = "missing.csv"
    write_manifest(path, [row])
    assert validate_reference_dataset(path)["status"] == "blocked"


def test_qc_cannot_claim_ground_truth_approval(tmp_path):
    path = tmp_path / "manifest.csv"
    build_session(tmp_path)
    (tmp_path / "qc.json").write_text(json.dumps({
        "session_id": "s1", "status": "review_workflow_complete",
        "errors": [], "warnings": [], "ground_truth_approved": True,
    }), encoding="utf-8")
    write_manifest(path, [build_session(tmp_path)])
    report = validate_reference_dataset(path)
    assert report["status"] == "blocked"
    assert any("must not claim ground-truth approval" in e for e in report["errors"])


def test_participant_leakage_across_splits_is_blocked(tmp_path):
    path = tmp_path / "manifest.csv"
    first = build_session(tmp_path, sid="s1", participant="p1", split="train")
    second = build_session(tmp_path, sid="s2", participant="p1", split="test")
    # Give the second session its own linked files and review records.
    for source, target in [("pred.jsonl", "pred2.jsonl"), ("a.csv", "a2.csv"),
                           ("b.csv", "b2.csv"), ("truth.csv", "truth2.csv"),
                           ("review.csv", "review2.csv"), ("qc.json", "qc2.json")]:
        (tmp_path / target).write_text((tmp_path / source).read_text(encoding="utf-8"), encoding="utf-8")
    second.update({
        "predictions_path": "pred2.jsonl", "reviewer_a_path": "a2.csv",
        "reviewer_b_path": "b2.csv", "ground_truth_path": "truth2.csv",
        "review_summary_path": "review2.csv", "review_qc_report_path": "qc2.json",
    })
    write_manifest(path, [first, second])
    report = validate_reference_dataset(path)
    assert report["status"] == "blocked"
    assert any("leakage" in e.lower() for e in report["errors"])


def test_review_summary_must_match_session_id(tmp_path):
    path = tmp_path / "manifest.csv"
    build_session(tmp_path, sid="expected")
    review = {
        "session_id": "other", "rep_index": "1", "reviewer_a_id": "ra", "reviewer_b_id": "rb",
        "protocol_version": "squat-review-v0.1", "clip_quality_a": "usable",
        "clip_quality_b": "usable", "assessability_a": "assessable",
        "assessability_b": "assessable", "rep_completeness_a": "complete",
        "rep_completeness_b": "complete", "phase_annotation_status_a": "complete",
        "phase_annotation_status_b": "complete", "adjudication_status": "not_required",
        "observable_notes": "Visible", "uncertainty_reason": "", "adjudication_notes": "",
    }
    write_csv(tmp_path / "review.csv", REVIEW_FIELDS, [review])
    write_manifest(path, [build_session(tmp_path, sid="expected")])
    report = validate_reference_dataset(path)
    assert report["status"] == "blocked"


def test_uncleared_license_blocks_session(tmp_path):
    path = tmp_path / "manifest.csv"
    row = build_session(tmp_path)
    row["license_status"] = "unknown"
    write_manifest(path, [row])
    assert validate_reference_dataset(path)["status"] == "blocked"


def test_manifest_requires_all_linkage_fields(tmp_path):
    path = tmp_path / "manifest.csv"
    path.write_text("session_id,participant_id\ns1,p1\n", encoding="utf-8")
    try:
        validate_reference_dataset(path)
    except ValueError as exc:
        assert "missing columns" in str(exc)
    else:
        raise AssertionError("Expected missing-column error")