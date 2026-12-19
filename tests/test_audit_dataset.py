import csv

import pytest

from scripts.audit_dataset import audit_manifest


FIELDS = [
    "session_id", "participant_id", "predictions_path", "ground_truth_path", "split",
    "camera_view", "fps", "occlusion_level", "lighting", "clothing",
    "consent_status", "source", "license_status", "annotation_status",
]


def write_manifest(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def row(session, participant, split, **overrides):
    value = {
        "session_id": session, "participant_id": participant,
        "predictions_path": "pred.jsonl", "ground_truth_path": "truth.csv",
        "split": split, "camera_view": "front", "fps": "30",
        "occlusion_level": "low", "lighting": "indoor",
        "clothing": "sportswear", "consent_status": "documented",
        "source": "consented_collection", "license_status": "cleared",
        "annotation_status": "adjudicated",
    }
    value.update(overrides)
    return value


def test_complete_manifest_reports_metadata_complete(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [
        row("s1", "p1", "train"),
        row("s2", "p2", "validation"),
        row("s3", "p3", "test"),
    ])
    report = audit_manifest(path, minimum_test_participants=1)
    assert report["status"] == "metadata_complete"
    assert report["participant_count"] == 3
    assert report["split_summary"]["test"]["participants"] == 1


def test_missing_capture_metadata_is_warned(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [row("s1", "p1", "train", lighting="")])
    report = audit_manifest(path)
    assert report["status"] == "review_required"
    assert any("lighting" in warning for warning in report["warnings"])


def test_participant_leakage_is_error(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [
        row("s1", "p1", "train"),
        row("s2", "p1", "test"),
    ])
    report = audit_manifest(path)
    assert report["status"] == "error"
    assert "p1" in report["errors"][0]


def test_duplicate_session_is_error(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [
        row("s1", "p1", "train"),
        row("s1", "p2", "test"),
    ])
    report = audit_manifest(path)
    assert any("Duplicate session" in error for error in report["errors"])


def test_invalid_fps_is_error(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [row("s1", "p1", "train", fps="zero")])
    report = audit_manifest(path)
    assert any("FPS" in error for error in report["errors"])


def test_small_test_split_is_warning_not_error(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [row("s1", "p1", "test")])
    report = audit_manifest(path, minimum_test_participants=3)
    assert report["status"] == "review_required"
    assert not report["errors"]
    assert any("test participant" in warning for warning in report["warnings"])


def test_invalid_minimum_test_participants_rejected(tmp_path):
    path = tmp_path / "manifest.csv"
    write_manifest(path, [row("s1", "p1", "train")])
    with pytest.raises(ValueError):
        audit_manifest(path, minimum_test_participants=0)
