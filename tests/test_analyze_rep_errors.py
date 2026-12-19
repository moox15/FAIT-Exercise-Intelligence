import pytest

from scripts.analyze_rep_errors import analyze_rep_errors


def frame(timestamp, phase="ready", event="none", frame_index=None):
    return {
        "timestamp_ms": timestamp,
        "frame_index": frame_index,
        "rep_tracking": {"phase": phase, "event": event, "valid": True},
    }


def test_classifies_true_positive_false_positive_and_false_negative():
    records = [
        frame(900, "ascending"),
        frame(1100, "ready", "rep_completed", 11),
        frame(3000, "descending", "rep_completed", 30),
        frame(5000, "bottom"),
    ]
    report = analyze_rep_errors(records, [1000, 4000], tolerance_ms=200,
                                context_window_ms=500)

    assert report["summary"]["true_positives"] == 1
    assert report["summary"]["false_positives"] == 1
    assert report["summary"]["false_negatives"] == 1
    tp = next(item for item in report["per_event_diagnostics"]
              if item["classification"] == "true_positive")
    assert tp["timing_error_ms"] == 100
    assert tp["timing_direction"] == "late"
    assert tp["phase_context"]["phase"] == "ready"


def test_empty_predictions_marks_all_truth_as_false_negative():
    report = analyze_rep_errors([], [100, 200])
    assert report["summary"]["false_negatives"] == 2
    assert report["summary"]["false_positives"] == 0
    assert report["per_event_diagnostics"][0]["phase_context"]["phase"] is None


def test_missing_phase_is_reported_as_unavailable():
    report = analyze_rep_errors([
        {"timestamp_ms": 100, "rep_tracking": {"event": "rep_completed"}}
    ], [100])
    assert report["phase_context_counts"]["unknown_or_outside_window"]["true_positive"] == 1
    assert any("No rep_tracking.phase" in warning for warning in report["warnings"])


def test_context_outside_window_is_not_assigned_a_phase():
    report = analyze_rep_errors([frame(100, "descending", "rep_completed")],
                                [1000], context_window_ms=0)
    missed = next(item for item in report["per_event_diagnostics"]
                  if item["classification"] == "false_negative")
    assert missed["phase_context"]["phase"] is None
    assert missed["phase_context"]["within_context_window"] is False


@pytest.mark.parametrize("tolerance,window", [(-1, 0), (0, -1)])
def test_rejects_negative_tolerances(tolerance, window):
    with pytest.raises(ValueError):
        analyze_rep_errors([frame(100)], [100], tolerance, window)


def test_rejects_missing_or_invalid_prediction_timestamps():
    with pytest.raises(ValueError):
        analyze_rep_errors([{"rep_tracking": {"phase": "ready"}}], [])
