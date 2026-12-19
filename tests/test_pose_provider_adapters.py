from src.ingestion.providers import (
    MEDIAPIPE_POSE_33_INDEX_TO_NAME, map_indexed_landmarks, mediapipe_pose_33_to_fait,
)


def make_landmark(value):
    return {"x": value, "y": value + 1, "z": value + 2, "visibility": 0.9}


def test_mediapipe_adapter_maps_known_indices_and_retains_source_index():
    source = [make_landmark(float(i)) for i in range(33)]
    result = mediapipe_pose_33_to_fait(source, coordinate_space="mediapipe_world")
    by_name = {item["name"]: item for item in result["landmarks"]}
    assert by_name["left_knee"]["source_index"] == 25
    assert by_name["right_ankle"]["id"] == 28
    assert result["mapping_report"]["mapping_complete"] is True
    assert result["mapping_report"]["mapped_landmark_count"] == 33


def test_missing_source_landmark_is_reported_not_fabricated():
    source = [make_landmark(float(i)) for i in range(25)]
    result = mediapipe_pose_33_to_fait(source, coordinate_space="normalized_image")
    assert "left_knee" in result["mapping_report"]["missing_landmarks"]
    assert all(item["name"] != "left_knee" for item in result["landmarks"])
    assert result["mapping_report"]["mapping_complete"] is False


def test_custom_mapping_supports_sparse_provider_topology():
    source = {0: make_landmark(1.0), 5: make_landmark(2.0)}
    result = map_indexed_landmarks(
        source, {0: "left_shoulder", 5: "left_hip", 9: "left_knee"},
        coordinate_space="pixel", source_schema="custom_sparse_v1",
    )
    assert [item["name"] for item in result["landmarks"]] == ["left_shoulder", "left_hip"]
    assert result["mapping_report"]["missing_landmarks"] == ["left_knee"]
    assert result["mapping_report"]["unmapped_source_indices"] == []


def test_duplicate_target_names_rejected():
    source = [make_landmark(1.0), make_landmark(2.0)]
    try:
        map_indexed_landmarks(source, {0: "joint", 1: "joint"}, coordinate_space="pixel", source_schema="x")
    except ValueError as exc:
        assert "must be unique" in str(exc)
    else:
        raise AssertionError("expected duplicate mapping rejection")


def test_metadata_must_be_explicit():
    try:
        map_indexed_landmarks([], {}, coordinate_space="", source_schema="x")
    except ValueError as exc:
        assert "must be explicit" in str(exc)
    else:
        raise AssertionError("expected metadata validation error")


def test_mapping_rejects_negative_indices():
    try:
        map_indexed_landmarks([], {-1: "nose"}, coordinate_space="pixel", source_schema="x")
    except ValueError as exc:
        assert "non-negative" in str(exc)
    else:
        raise AssertionError("expected invalid index rejection")
def test_sparse_mapping_reports_unmapped_source_indices():
    source = {0: make_landmark(1.0), 5: make_landmark(2.0), 7: make_landmark(3.0)}
    result = map_indexed_landmarks(
        source, {0: "left_shoulder", 5: "left_hip"},
        coordinate_space="pixel", source_schema="custom_sparse_v1",
    )
    assert result["mapping_report"]["unmapped_source_indices"] == [7]

def test_provider_adapter_rejects_non_finite_coordinates():
    source = [make_landmark(float(i)) for i in range(33)]
    source[25]["x"] = float("nan")
    try:
        mediapipe_pose_33_to_fait(source, coordinate_space="mediapipe_world")
    except ValueError as exc:
        assert "non-finite coordinate" in str(exc)
    else:
        raise AssertionError("expected non-finite coordinate rejection")


def test_provider_adapter_rejects_out_of_range_visibility():
    source = [make_landmark(float(i)) for i in range(33)]
    source[25]["visibility"] = 1.2
    try:
        mediapipe_pose_33_to_fait(source, coordinate_space="mediapipe_world")
    except ValueError as exc:
        assert "visibility" in str(exc) and "[0, 1]" in str(exc)
    else:
        raise AssertionError("expected invalid visibility rejection")


def test_provider_adapter_rejects_non_numeric_presence():
    source = [make_landmark(float(i)) for i in range(33)]
    source[25]["presence"] = "unknown"
    try:
        mediapipe_pose_33_to_fait(source, coordinate_space="mediapipe_world")
    except ValueError as exc:
        assert "presence" in str(exc)
    else:
        raise AssertionError("expected invalid presence rejection")
