import pytest

from scripts.compare_annotations import compare_timestamps


def test_exact_agreement():
    report = compare_timestamps([100, 500, 900], [100, 500, 900])
    assert report["matched_events"] == 3
    assert report["event_f1"] == 1.0
    assert report["review_required"] is False
    assert report["mean_absolute_timestamp_difference_ms"] == 0


def test_tolerance_boundary_is_inclusive():
    report = compare_timestamps([1000], [1250], tolerance_ms=250)
    assert report["matched_events"] == 1
    assert report["matches"][0]["absolute_difference_ms"] == 250


def test_unmatched_events_are_reported_for_review():
    report = compare_timestamps([100, 500], [110, 900], tolerance_ms=50)
    assert report["matched_events"] == 1
    assert report["unmatched_annotator_a"] == [500]
    assert report["unmatched_annotator_b"] == [900]
    assert report["review_required"] is True


def test_matching_maximizes_cardinality_before_minimizing_error():
    report = compare_timestamps([0, 200], [100], tolerance_ms=150)
    assert report["matched_events"] == 1
    assert report["matches"][0]["annotator_a_timestamp_ms"] == 0


def test_empty_both_sides_is_perfect_empty_agreement():
    report = compare_timestamps([], [])
    assert report["matched_events"] == 0
    assert report["event_f1"] == 1.0
    assert report["review_required"] is False


def test_one_empty_side_requires_review():
    report = compare_timestamps([100], [])
    assert report["event_f1"] == 0.0
    assert report["review_required"] is True


def test_negative_tolerance_rejected():
    with pytest.raises(ValueError):
        compare_timestamps([100], [100], tolerance_ms=-1)


def test_negative_timestamp_rejected():
    with pytest.raises(ValueError):
        compare_timestamps([-1], [100])
