import io
import json
import zipfile

import pytest

from src.dataset.assessment_dataset import (
    assessment_stub,
    build_dataset_bundle,
)


def sample_jsonl():
    record = {
        "frame_index": 1,
        "timestamp_ms": 0,
        "pose_detected": True,
        "landmarks": [
            {"id": 0, "x": 0.1, "y": 0.2, "z": 0.0, "visibility": 0.9,
             "coordinate_space": "normalized_image"}
        ],
        "world_landmarks": [
            {"id": 0, "x": 0.01, "y": 0.02, "z": -0.03, "visibility": 0.9,
             "coordinate_space": "mediapipe_world"}
        ],
        "kinematics": {"valid": True},
    }
    return json.dumps(record)


def test_assessment_abstains_until_validated_model_exists():
    result = assessment_stub("data_quality_usable_for_measurements")
    assert result["status"] == "cannot_assess"
    assert result["label"] is None
    assert result["training_eligible"] is False


def test_dataset_bundle_contains_image_and_world_landmarks_and_no_fake_label():
    bundle = build_dataset_bundle(
        sample_jsonl(),
        session_id="session_test_001",
        exercise_id="bodyweight_squat",
        camera_view="side",
        quality_report={"session_validation": {"status": "data_quality_usable_for_measurements"}},
    )
    with zipfile.ZipFile(io.BytesIO(bundle)) as archive:
        metadata = json.loads(archive.read("metadata.json"))
        frame = json.loads(archive.read("frames.jsonl").decode().splitlines()[0])
        image_csv = archive.read("image_landmarks.csv").decode()
        world_csv = archive.read("world_landmarks.csv").decode()
    assert metadata["frame_count"] == 1
    assert metadata["assessment"]["status"] == "cannot_assess"
    assert metadata["assessment"]["training_eligible"] is False
    assert frame["world_landmarks"][0]["coordinate_space"] == "mediapipe_world"
    assert "normalized_image" in image_csv
    assert "mediapipe_world" in world_csv


def test_dataset_bundle_rejects_empty_or_invalid_jsonl():
    with pytest.raises(ValueError):
        build_dataset_bundle(
            "",
            session_id="s1",
            exercise_id="bodyweight_squat",
            camera_view="side",
            quality_report={},
        )
    with pytest.raises(ValueError):
        build_dataset_bundle(
            "{bad json",
            session_id="s1",
            exercise_id="bodyweight_squat",
            camera_view="side",
            quality_report={},
        )
