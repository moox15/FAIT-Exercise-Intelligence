"""Evaluate predicted squat rep-completion events against manual timestamps."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path
from statistics import mean, median
from typing import Any, Iterable


def match_events(predicted_ms: Iterable[int], ground_truth_ms: Iterable[int], tolerance_ms: int):
    if tolerance_ms < 0:
        raise ValueError("tolerance_ms must be non-negative")
    predicted = sorted(int(v) for v in predicted_ms)
    truth = sorted(int(v) for v in ground_truth_ms)
    unmatched = set(range(len(predicted)))
    matches = []
    for truth_time in truth:
        candidates = [(abs(predicted[i] - truth_time), predicted[i], i)
                      for i in unmatched
                      if abs(predicted[i] - truth_time) <= tolerance_ms]
        if candidates:
            _, predicted_time, index = min(candidates)
            unmatched.remove(index)
            matches.append({"ground_truth_timestamp_ms": truth_time,
                            "predicted_timestamp_ms": predicted_time,
                            "error_ms": predicted_time - truth_time})
    tp = len(matches)
    fp = len(predicted) - tp
    fn = len(truth) - tp
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"true_positives": tp, "false_positives": fp, "false_negatives": fn,
            "precision": precision, "recall": recall, "f1": f1,
            "predicted_rep_count": len(predicted), "ground_truth_rep_count": len(truth),
            "count_error": len(predicted) - len(truth),
            "absolute_count_error": abs(len(predicted) - len(truth)),
            "mean_absolute_event_timing_error_ms":
                mean(abs(m["error_ms"]) for m in matches) if matches else None,
            "median_absolute_event_timing_error_ms":
                median(abs(m["error_ms"]) for m in matches) if matches else None,
            "matches": matches}


def evaluate_records(records: list[dict[str, Any]], ground_truth_ms: Iterable[int],
                     tolerance_ms: int = 750) -> dict[str, Any]:
    predicted = []
    valid_frames = 0
    for record in records:
        tracking = record.get("rep_tracking") or {}
        if tracking.get("valid") is True:
            valid_frames += 1
        if tracking.get("event") == "rep_completed":
            predicted.append(int(record["timestamp_ms"]))
    metrics = match_events(predicted, ground_truth_ms, tolerance_ms)
    total = len(records)
    metrics.update({
        "evaluation_version": "0.1",
        "matching_tolerance_ms": tolerance_ms,
        "total_frames": total,
        "valid_tracking_frames": valid_frames,
        "tracking_valid_frame_ratio": valid_frames / total if total else 0.0,
        "warning": "Offline event-count evaluation only; it does not validate form quality or clinical safety."
    })
    return metrics


def load_ground_truth(path: Path) -> list[int]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or "rep_completion_timestamp_ms" not in reader.fieldnames:
            raise ValueError("Ground-truth CSV must contain rep_completion_timestamp_ms column")
        return [int(row["rep_completion_timestamp_ms"])
                for row in reader if row.get("rep_completion_timestamp_ms", "").strip()]


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate FAIT squat rep-counter output.")
    parser.add_argument("--predictions", required=True, type=Path,
                        help="JSONL exported by FAIT Streamlit app")
    parser.add_argument("--ground-truth", required=True, type=Path,
                        help="CSV of manually annotated rep completion timestamps")
    parser.add_argument("--tolerance-ms", type=int, default=750)
    parser.add_argument("--output", type=Path, default=None,
                        help="Optional path for JSON metrics report")
    args = parser.parse_args()
    records = []
    with args.predictions.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at line {line_number}: {exc}") from exc
    report = evaluate_records(records, load_ground_truth(args.ground_truth), args.tolerance_ms)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
