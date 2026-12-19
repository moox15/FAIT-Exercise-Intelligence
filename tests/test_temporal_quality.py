import pytest

from src.ingestion.pose_records import normalize_pose_record
from src.ingestion.temporal_quality import audit_pose_stream

META = {
    "session_id": "s1", "provider": "mediapipe", "model_version": "v1",
    "coordinate_space": "world", "units": "meter", "landmark_schema": "pose33",
}


def frame(index, timestamp, names=("left_knee", "right_knee"), detected=True):
    landmarks = [
        {"name": name, "x": 0.1, "y": 0.2, "z": 0.3}
        for name in names
    ] if detected else []
    return normalize_pose_record({
        "frame_index": index, "timestamp_ms": timestamp,
        "pose_detected": detected, "landmarks": landmarks,
    }, META)


def test_regular_stream_is_usable_without_assuming_fps():
    report = audit_pose_stream([frame(0, 0), frame(1, 33), frame(2, 66)])
    assert report["status"] == "stream_usable_for_measurements"
    assert report["timestamp_interval_ms"]["median"] == 33
    assert report["configured_fps_check"]["expected_fps"] is None


def test_frame_index_gap_is_reported_but_not_called_confirmed_drop():
    report = audit_pose_stream([frame(0, 0), frame(2, 66)])
    assert report["status"] == "review_required"
    assert report["frame_index_gaps"][0]["missing_frame_indices"] == 1
    assert "Observed timestamp gaps do not prove dropped source frames." in report["limitations"]


def test_pose_loss_requires_review():
    report = audit_pose_stream([frame(0, 0), frame(1, 33, detected=False), frame(2, 66)])
    assert report["pose_missing_frame_indices"] == [1]
    assert "pose_not_detected_in_some_frames" in report["issues"]


def test_configured_gap_limit_is_applied_only_when_provided():
    rows = [frame(0, 0), frame(1, 100)]
    assert audit_pose_stream(rows)["status"] == "stream_usable_for_measurements"
    report = audit_pose_stream(rows, max_gap_ms=80)
    assert report["status"] == "review_required"
    assert report["timestamp_interval_ms"]["long_gap_record_positions"] == [1]


def test_expected_fps_check_uses_explicit_tolerance():
    report = audit_pose_stream(
        [frame(0, 0), frame(1, 40), frame(2, 80)],
        expected_fps=30, fps_tolerance_ratio=0.1,
    )
    assert report["status"] == "review_required"
    assert len(report["configured_fps_check"]["deviation_record_positions"]) == 2


def test_landmark_coverage_requires_explicit_expected_names_and_threshold():
    rows = [frame(0, 0, names=("left_knee",)), frame(1, 33, names=("left_knee", "right_knee"))]
    report = audit_pose_stream(
        rows, expected_landmarks=("left_knee", "right_knee"),
        minimum_landmark_coverage=0.75,
    )
    assert report["landmark_coverage"]["mean_ratio"] == 0.75
    assert report["status"] == "stream_usable_for_measurements"


def test_empty_and_single_frame_streams_are_not_usable():
    assert audit_pose_stream([])["status"] == "insufficient_data"
    assert audit_pose_stream([frame(0, 0)])["status"] == "insufficient_data"


@pytest.mark.parametrize("kwargs", [
    {"expected_fps": 0}, {"max_gap_ms": -1},
    {"minimum_landmark_coverage": 1.1}, {"fps_tolerance_ratio": -0.1},
])
def test_invalid_thresholds_are_rejected(kwargs):
    with pytest.raises(ValueError):
        audit_pose_stream([frame(0, 0), frame(1, 33)], **kwargs)


def test_non_monotonic_records_are_flagged_not_silently_reordered():
    report = audit_pose_stream([frame(0, 0), frame(2, 66), frame(1, 99)])
    assert report["status"] == "review_required"
    assert report["non_monotonic_record_positions"] == [2]


def test_in_app_quality_record_uses_named_world_landmarks():
    from src.ingestion.temporal_quality import make_temporal_quality_record

    record = make_temporal_quality_record(
        0, 0, {"left_knee": {"x": 0.1, "y": 0.2, "z": 0.3}},
        pose_available=True,
    )
    assert record["schema"] == "fait_pose_frame_v1"
    assert record["landmarks"][0]["name"] == "left_knee"


def test_in_app_quality_record_does_not_claim_measurement_pose_without_world_points():
    from src.ingestion.temporal_quality import make_temporal_quality_record

    record = make_temporal_quality_record(0, 0, {}, pose_available=False)
    assert record["pose_detected"] is False
    assert record["landmarks"] == []


CONFIDENCE_NAMES = ("left_knee", "right_knee")


def confidence_frame(index, timestamp, values):
    landmarks = [
        {"name": name, "x": 0.1, "y": 0.2, "z": 0.3, **confidence}
        for name, confidence in values.items()
    ]
    return normalize_pose_record({
        "frame_index": index, "timestamp_ms": timestamp,
        "pose_detected": True, "landmarks": landmarks,
    }, META)


def test_visibility_below_threshold_requires_review():
    rows = [
        confidence_frame(0, 0, {"left_knee": {"visibility": 0.9}, "right_knee": {"visibility": 0.8}}),
        confidence_frame(1, 33, {"left_knee": {"visibility": 0.4}, "right_knee": {"visibility": 0.8}}),
    ]
    report = audit_pose_stream(
        rows, expected_landmarks=CONFIDENCE_NAMES,
        min_visibility=0.5, require_visibility=True,
    )
    assert report["status"] == "review_required"
    assert report["confidence_quality"]["visibility"]["low_confidence_count"] == 1
    assert "landmark_visibility_below_configured_minimum" in report["issues"]


def test_missing_required_visibility_requires_review():
    rows = [
        confidence_frame(0, 0, {"left_knee": {"visibility": 0.9}, "right_knee": {}}),
        confidence_frame(1, 33, {"left_knee": {"visibility": 0.9}, "right_knee": {"visibility": 0.8}}),
    ]
    report = audit_pose_stream(
        rows, expected_landmarks=CONFIDENCE_NAMES,
        min_visibility=0.5, require_visibility=True,
    )
    assert report["confidence_quality"]["visibility"]["missing_count"] == 1
    assert "required_landmark_visibility_missing" in report["issues"]


def test_presence_threshold_is_optional_and_checked_when_supplied():
    rows = [
        confidence_frame(0, 0, {"left_knee": {"presence": 0.4}, "right_knee": {"presence": 0.9}}),
        confidence_frame(1, 33, {"left_knee": {"presence": 0.8}, "right_knee": {"presence": 0.9}}),
    ]
    report = audit_pose_stream(
        rows, expected_landmarks=CONFIDENCE_NAMES,
        min_presence=0.5,
    )
    assert report["confidence_quality"]["presence"]["low_confidence_count"] == 1
    assert "landmark_presence_below_configured_minimum" in report["issues"]


def test_confidence_gate_requires_expected_landmark_set():
    with pytest.raises(ValueError, match="expected_landmarks"):
        audit_pose_stream([frame(0, 0), frame(1, 33)], min_visibility=0.5)


def test_quality_record_preserves_and_validates_confidence():
    from src.ingestion.temporal_quality import make_temporal_quality_record

    record = make_temporal_quality_record(
        0, 0, {"left_knee": {"x": 0.1, "y": 0.2, "z": 0.3, "visibility": 0.7}},
        pose_available=True,
    )
    assert record["landmarks"][0]["visibility"] == 0.7
    with pytest.raises(ValueError, match="visibility"):
        make_temporal_quality_record(
            0, 0, {"left_knee": {"x": 0.1, "y": 0.2, "z": 0.3, "visibility": 1.5}},
            pose_available=True,
        )
