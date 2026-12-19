import json

import pytest

from src.ingestion.pose_records import CANONICAL_SCHEMA, normalize_jsonl, normalize_pose_record

METADATA = {
    "session_id": "s1", "provider": "mediapipe", "model_version": "vX",
    "coordinate_space": "mediapipe_world", "units": "meter",
    "landmark_schema": "mediapipe_pose_33",
}


def frame(index=0, timestamp=0):
    return {
        "frame_index": index, "timestamp_ms": timestamp, "pose_detected": True,
        "landmarks": [
            {"id": 25, "name": "left_knee", "x": 0.1, "y": 0.2, "z": 0.3, "visibility": 0.9},
            {"id": 27, "name": "left_ankle", "x": 0.2, "y": 0.4, "z": 0.5, "presence": 1.0},
        ],
    }


def test_normalize_preserves_coordinates_and_explicit_metadata():
    result = normalize_pose_record(frame(), METADATA)
    assert result["schema"] == CANONICAL_SCHEMA
    assert result["landmarks"][0]["x"] == 0.1
    assert result["landmarks"][0]["coordinate_space"] == "mediapipe_world"
    assert result["units"] == "meter"
    assert result["provenance"]["coordinate_values_transformed"] is False


def test_missing_metadata_is_rejected():
    with pytest.raises(ValueError, match="missing explicit ingestion metadata"):
        normalize_pose_record(frame(), {**METADATA, "units": ""})


def test_duplicate_landmark_names_rejected():
    item = frame()
    item["landmarks"][1]["name"] = "left_knee"
    with pytest.raises(ValueError, match="duplicate landmark name"):
        normalize_pose_record(item, METADATA)


def test_non_finite_coordinate_rejected():
    item = frame()
    item["landmarks"][0]["x"] = float("nan")
    with pytest.raises(ValueError, match="must be finite"):
        normalize_pose_record(item, METADATA)


def test_confidence_outside_unit_interval_rejected():
    item = frame()
    item["landmarks"][0]["visibility"] = 1.1
    with pytest.raises(ValueError, match=r"must be in \[0, 1\]"):
        normalize_pose_record(item, METADATA)


def test_pose_missing_landmarks_rejected():
    item = frame()
    item["landmarks"] = []
    with pytest.raises(ValueError, match="no landmarks"):
        normalize_pose_record(item, METADATA)


def test_no_pose_frame_must_not_contain_landmarks():
    item = frame()
    item["pose_detected"] = False
    with pytest.raises(ValueError, match="landmarks were supplied"):
        normalize_pose_record(item, METADATA)


def test_no_pose_frame_without_landmarks_is_valid():
    item = {"frame_index": 0, "timestamp_ms": 0, "pose_detected": False, "landmarks": []}
    result = normalize_pose_record(item, METADATA)
    assert result["pose_detected"] is False
    assert result["landmarks"] == []


def test_duplicate_or_negative_landmark_ids_rejected():
    item = frame()
    item["landmarks"][1]["id"] = 25
    with pytest.raises(ValueError, match="unique and non-negative"):
        normalize_pose_record(item, METADATA)


def test_jsonl_enforces_monotonic_frame_and_timestamp(tmp_path):
    source = tmp_path / "in.jsonl"
    output = tmp_path / "out.jsonl"
    source.write_text("\n".join(json.dumps(frame(i, i * 33)) for i in (0, 1, 1)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="frame_index must strictly increase"):
        normalize_jsonl(source, output, METADATA)
    assert not output.exists()


def test_jsonl_writes_canonical_records(tmp_path):
    source = tmp_path / "in.jsonl"
    output = tmp_path / "out.jsonl"
    source.write_text(json.dumps(frame(0, 1)) + "\n" + json.dumps(frame(1, 34)) + "\n", encoding="utf-8")
    report = normalize_jsonl(source, output, METADATA)
    records = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
    assert report["record_count"] == 2
    assert all(item["schema"] == CANONICAL_SCHEMA for item in records)


def test_timestamp_must_strictly_increase(tmp_path):
    source = tmp_path / "in.jsonl"
    output = tmp_path / "out.jsonl"
    source.write_text(json.dumps(frame(0, 10)) + "\n" + json.dumps(frame(1, 10)) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="timestamp_ms must strictly increase"):
        normalize_jsonl(source, output, METADATA)