import pytest

from scripts.evaluate_phase_detection import evaluate_phase_records


def frame(timestamp, phase, valid=True):
    return {"timestamp_ms": timestamp, "rep_tracking": {"phase": phase, "valid": valid}}


def annotation(phase, start, end):
    return {"rep_index": 1, "phase": phase, "start_ms": start, "end_ms": end}


def test_frame_metrics_and_interval_iou_for_perfect_mapped_phase():
    records = [
        frame(0, "descending"), frame(100, "descending"),
        frame(200, "bottom"), frame(300, "bottom"),
        frame(400, "ascending"), frame(500, "ascending"), frame(600, "ready"),
    ]
    truth = [
        annotation("descent", 0, 200),
        annotation("bottom_transition", 200, 400),
        annotation("ascent", 400, 600),
    ]
    report = evaluate_phase_records(
        records, truth,
        {"descending": "descent", "bottom": "bottom_transition", "ascending": "ascent"},
        max_gap_ms=250, iou_threshold=0.5,
    )
    assert report["frame_level"]["accuracy"] == 1.0
    assert report["interval_level"]["matched_segments"] == 3
    assert report["interval_level"]["mean_temporal_iou"] == 1.0


def test_unmapped_prediction_is_counted_not_silently_remapped():
    report = evaluate_phase_records(
        [frame(0, "ready"), frame(100, "ready")],
        [annotation("setup", 0, 200)],
        {"descending": "descent"}, max_gap_ms=0,
    )
    assert report["frame_level"]["confusion_matrix_rows_ground_truth_columns_prediction"]["setup"]["unmapped:ready"] == 2


def test_invalid_frames_become_unavailable():
    report = evaluate_phase_records(
        [frame(0, "descending", valid=False)],
        [annotation("descent", 0, 100)],
        {"descending": "descent"}, max_gap_ms=0,
    )
    assert report["frame_level"]["unavailable_prediction_frames"] == 1
    assert report["frame_level"]["per_phase"]["descent"]["recall"] == 0.0


def test_prediction_gap_is_respected():
    report = evaluate_phase_records(
        [frame(0, "descending"), frame(1000, "descending")],
        [annotation("descent", 400, 600)],
        {"descending": "descent"}, max_gap_ms=100,
    )
    assert report["frame_level"]["unavailable_prediction_frames"] == 0
    # No prediction sample lies inside the ground-truth interval, so no frame is scored.
    assert report["frame_level"]["evaluated_frames"] == 0


@pytest.mark.parametrize("gap,threshold", [(-1, 0.5), (0, 0), (0, 1.1)])
def test_rejects_invalid_evaluation_parameters(gap, threshold):
    with pytest.raises(ValueError):
        evaluate_phase_records([], [], {"descending": "descent"}, gap, threshold)


def test_rejects_duplicate_prediction_timestamps():
    with pytest.raises(ValueError, match="unique"):
        evaluate_phase_records(
            [frame(100, "descending"), frame(100, "descending")],
            [annotation("descent", 0, 200)], {"descending": "descent"},
        )


def test_rejects_overlapping_ground_truth_intervals():
    with pytest.raises(ValueError, match="must not overlap"):
        evaluate_phase_records(
            [frame(0, "descending"), frame(100, "descending")],
            [annotation("descent", 0, 150), annotation("ascent", 100, 200)],
            {"descending": "descent"},
        )


def test_missing_phase_samples_produce_no_false_accuracy_claim():
    report = evaluate_phase_records([], [annotation("descent", 0, 100)],
                                    {"descending": "descent"})
    assert report["frame_level"]["accuracy"] is None
    assert report["interval_level"]["matched_segments"] == 0
