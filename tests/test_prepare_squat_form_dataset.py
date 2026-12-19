import json

from scripts.prepare_squat_form_dataset import prepare_dataset
from src.dataset.annotation_review import audit_rep_annotation


def valid_record(session="session_001", participant="participant_001", split="train", rep=1):
    return {
        "session_id": session,
        "participant_id": participant,
        "split": split,
        "exercise_id": "bodyweight_squat",
        "rep_index": rep,
        "rep_start_timestamp_ms": 1000,
        "rep_end_timestamp_ms": 2500,
        "protocol_version": "squat_form_v0.1-draft",
        "clip_quality": "assessable",
        "consent_for_research": True,
        "review_state": "adjudicated",
        "reviewer_a": {"reviewer_id": "reviewer_a", "label": "correct"},
        "reviewer_b": {"reviewer_id": "reviewer_b", "label": "correct"},
        "adjudicator_id": "adjudicator_1",
        "adjudicated_label": "correct",
        "adjudication_note": "Agreed after independent review.",
        "evidence": [{"frame_index": 42, "timestamp_ms": 1680, "indicator_id": "candidate_knee_path"}],
    }


def test_cannot_assess_is_never_binary_training_eligible():
    record = valid_record()
    record["adjudicated_label"] = "cannot_assess"
    result = audit_rep_annotation(record)
    assert result["training_eligible"] is False
    assert "cannot_assess_is_not_a_binary_training_class" in result["blockers"]


def test_prepare_dataset_exports_only_eligible_records(tmp_path):
    source = tmp_path / "reviews.jsonl"
    output = tmp_path / "eligible.jsonl"
    report_path = tmp_path / "audit.json"
    good = valid_record()
    bad = valid_record(session="session_002", participant="participant_002")
    bad["consent_for_research"] = False
    source.write_text(
        json.dumps(good) + "\n" + json.dumps(bad) + "\n",
        encoding="utf-8",
    )
    report = prepare_dataset(source, output, report_path)
    exported = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert len(exported) == 1
    assert exported[0]["session_id"] == "session_001"
    assert report["eligible_record_count"] == 1
    assert report["rejected_record_count"] == 1
    assert report["model_training_performed"] is False


def test_prepare_dataset_blocks_participant_split_leakage(tmp_path):
    source = tmp_path / "reviews.jsonl"
    output = tmp_path / "eligible.jsonl"
    report_path = tmp_path / "audit.json"
    train = valid_record(session="session_train", split="train", rep=1)
    test = valid_record(session="session_test", split="test", rep=1)
    test["participant_id"] = train["participant_id"]
    source.write_text(
        json.dumps(train) + "\n" + json.dumps(test) + "\n",
        encoding="utf-8",
    )
    report = prepare_dataset(source, output, report_path)
    assert report["status"] == "blocked"
    assert report["eligible_record_count"] == 0
    assert output.read_text(encoding="utf-8") == ""
    assert report["participant_split_leakage"]
