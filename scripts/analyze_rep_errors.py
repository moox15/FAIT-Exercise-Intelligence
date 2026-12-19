"""Diagnose rep-counter event errors with nearby predicted phase context.

Ground-truth files currently contain rep-completion timestamps only. Phase labels
reported here are snapshots from the prediction stream, never ground-truth phases.
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from typing import Any, Iterable


def _timestamp(record: dict[str, Any]) -> int:
    try:
        value = int(record["timestamp_ms"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Every prediction record must have an integer timestamp_ms") from exc
    if value < 0:
        raise ValueError("timestamp_ms must be non-negative")
    return value


def _phase_context(records: list[dict[str, Any]], timestamp_ms: int,
                   max_distance_ms: int | None) -> dict[str, Any]:
    if not records:
        return {"timestamp_ms": None, "phase": None, "distance_ms": None,
                "frame_index": None, "within_context_window": False}
    nearest = min(records, key=lambda item: (abs(_timestamp(item) - timestamp_ms),
                                              _timestamp(item)))
    distance = abs(_timestamp(nearest) - timestamp_ms)
    tracking = nearest.get("rep_tracking") or {}
    phase = tracking.get("phase")
    within = max_distance_ms is None or distance <= max_distance_ms
    return {
        "timestamp_ms": _timestamp(nearest),
        "phase": phase if within else None,
        "distance_ms": distance,
        "frame_index": nearest.get("frame_index"),
        "within_context_window": within,
    }


def analyze_rep_errors(records: list[dict[str, Any]], ground_truth_ms: Iterable[int],
                       tolerance_ms: int = 750,
                       context_window_ms: int = 1000) -> dict[str, Any]:
    if tolerance_ms < 0:
        raise ValueError("tolerance_ms must be non-negative")
    if context_window_ms < 0:
        raise ValueError("context_window_ms must be non-negative")
    ordered_records = sorted(records, key=_timestamp)
    truth = sorted(int(value) for value in ground_truth_ms)
    if any(value < 0 for value in truth):
        raise ValueError("Ground-truth timestamps must be non-negative")

    predicted_records = [
        record for record in ordered_records
        if (record.get("rep_tracking") or {}).get("event") == "rep_completed"
    ]
    unmatched_predictions = set(range(len(predicted_records)))
    matched_truth_indices: set[int] = set()
    diagnostics: list[dict[str, Any]] = []

    for truth_index, truth_time in enumerate(truth):
        candidates = [
            (abs(_timestamp(predicted_records[index]) - truth_time),
             _timestamp(predicted_records[index]), index)
            for index in unmatched_predictions
            if abs(_timestamp(predicted_records[index]) - truth_time) <= tolerance_ms
        ]
        if candidates:
            _, predicted_time, prediction_index = min(candidates)
            unmatched_predictions.remove(prediction_index)
            matched_truth_indices.add(truth_index)
            error = predicted_time - truth_time
            record = predicted_records[prediction_index]
            diagnostics.append({
                "classification": "true_positive",
                "ground_truth_timestamp_ms": truth_time,
                "predicted_timestamp_ms": predicted_time,
                "timing_error_ms": error,
                "timing_direction": "early" if error < 0 else "late" if error > 0 else "exact",
                "phase_context": _phase_context(ordered_records, predicted_time, context_window_ms),
            })
        else:
            diagnostics.append({
                "classification": "false_negative",
                "ground_truth_timestamp_ms": truth_time,
                "predicted_timestamp_ms": None,
                "timing_error_ms": None,
                "timing_direction": None,
                "phase_context": _phase_context(ordered_records, truth_time, context_window_ms),
            })

    for prediction_index in sorted(unmatched_predictions):
        record = predicted_records[prediction_index]
        predicted_time = _timestamp(record)
        diagnostics.append({
            "classification": "false_positive",
            "ground_truth_timestamp_ms": None,
            "predicted_timestamp_ms": predicted_time,
            "timing_error_ms": None,
            "timing_direction": None,
            "phase_context": _phase_context(ordered_records, predicted_time, context_window_ms),
        })

    tp = sum(item["classification"] == "true_positive" for item in diagnostics)
    fp = sum(item["classification"] == "false_positive" for item in diagnostics)
    fn = sum(item["classification"] == "false_negative" for item in diagnostics)
    timing_errors = [abs(item["timing_error_ms"]) for item in diagnostics
                     if item["classification"] == "true_positive"]
    phase_counts: dict[str, dict[str, int]] = {}
    for item in diagnostics:
        phase = item["phase_context"]["phase"] or "unknown_or_outside_window"
        bucket = phase_counts.setdefault(phase, {
            "true_positive": 0, "false_positive": 0, "false_negative": 0
        })
        bucket[item["classification"]] += 1

    frames_with_phase = sum(
        bool((record.get("rep_tracking") or {}).get("phase"))
        for record in ordered_records
    )
    warnings = [
        "Phase context comes from the nearest prediction record; it is not a manually annotated ground-truth phase.",
        "A completion event's phase is a state-machine snapshot at that timestamp and may represent the post-event state.",
        "False-negative phase context is the nearest available prediction snapshot to the missed ground-truth timestamp.",
        "This report evaluates repetition events only; it does not assess exercise form, injury risk, or clinical safety.",
    ]
    if ordered_records and frames_with_phase == 0:
        warnings.append("No rep_tracking.phase values were found; phase attribution is unavailable.")
    if not ordered_records:
        warnings.append("No prediction records were supplied; all ground-truth events are false negatives.")

    return {
        "analysis_version": "0.1",
        "matching_tolerance_ms": tolerance_ms,
        "phase_context_window_ms": context_window_ms,
        "summary": {
            "true_positives": tp,
            "false_positives": fp,
            "false_negatives": fn,
            "predicted_rep_count": len(predicted_records),
            "ground_truth_rep_count": len(truth),
            "mean_absolute_timing_error_ms": mean(timing_errors) if timing_errors else None,
            "early_matches": sum(item["timing_direction"] == "early" for item in diagnostics),
            "late_matches": sum(item["timing_direction"] == "late" for item in diagnostics),
            "exact_matches": sum(item["timing_direction"] == "exact" for item in diagnostics),
            "frames_with_phase": frames_with_phase,
            "total_prediction_frames": len(ordered_records),
        },
        "phase_context_counts": phase_counts,
        "per_event_diagnostics": diagnostics,
        "warnings": warnings,
    }


def load_ground_truth(path: Path) -> list[int]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "rep_completion_timestamp_ms" not in reader.fieldnames:
            raise ValueError("Ground-truth CSV must contain rep_completion_timestamp_ms column")
        return [int(row["rep_completion_timestamp_ms"])
                for row in reader if row.get("rep_completion_timestamp_ms", "").strip()]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze false/missed squat rep events with nearby predicted phase context."
    )
    parser.add_argument("--predictions", required=True, type=Path,
                        help="JSONL exported by the FAIT app")
    parser.add_argument("--ground-truth", required=True, type=Path,
                        help="CSV containing rep_completion_timestamp_ms")
    parser.add_argument("--tolerance-ms", type=int, default=750)
    parser.add_argument("--context-window-ms", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    records: list[dict[str, Any]] = []
    with args.predictions.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"JSONL line {line_number} must contain an object")
            records.append(value)

    report = analyze_rep_errors(records, load_ground_truth(args.ground_truth),
                                args.tolerance_ms, args.context_window_ms)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
