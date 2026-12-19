"""Evaluate predicted squat phases against independently annotated intervals."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any


def load_phase_annotations(path: Path) -> list[dict[str, Any]]:
    required = {"rep_index", "phase", "start_ms", "end_ms"}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("Phase CSV must contain columns: " + ", ".join(sorted(required)))
        rows = []
        for line_number, raw in enumerate(reader, 2):
            try:
                item = {
                    "rep_index": int(raw["rep_index"]),
                    "phase": (raw.get("phase") or "").strip(),
                    "start_ms": int(raw["start_ms"]),
                    "end_ms": int(raw["end_ms"]),
                }
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid phase annotation on line {line_number}") from exc
            if item["rep_index"] < 1 or not item["phase"] or item["start_ms"] < 0 or item["end_ms"] <= item["start_ms"]:
                raise ValueError(f"Invalid phase interval on line {line_number}")
            rows.append(item)
    rows.sort(key=lambda item: (item["start_ms"], item["end_ms"]))
    for previous, current in zip(rows, rows[1:]):
        if current["start_ms"] < previous["end_ms"]:
            raise ValueError("Ground-truth phase intervals must not overlap")
    return rows


def _timestamp(record: dict[str, Any]) -> int:
    try:
        value = int(record["timestamp_ms"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Every prediction record must have integer timestamp_ms") from exc
    if value < 0:
        raise ValueError("Prediction timestamps must be non-negative")
    return value


def _validate_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(records, key=_timestamp)
    times = [_timestamp(record) for record in ordered]
    if len(times) != len(set(times)):
        raise ValueError("Prediction timestamps must be unique")
    return ordered


def _ground_truth_at(annotations: list[dict[str, Any]], timestamp: int) -> str | None:
    for item in annotations:
        if item["start_ms"] <= timestamp < item["end_ms"]:
            return item["phase"]
    return None


def _prediction_at(records: list[dict[str, Any]], timestamp: int,
                   phase_map: dict[str, str], max_gap_ms: int) -> tuple[str | None, int | None]:
    if not records:
        return None, None
    nearest = min(records, key=lambda record: abs(_timestamp(record) - timestamp))
    distance = abs(_timestamp(nearest) - timestamp)
    if distance > max_gap_ms:
        return None, distance
    tracking = nearest.get("rep_tracking") or {}
    if tracking.get("valid") is not True:
        return None, distance
    raw_phase = tracking.get("phase")
    return phase_map.get(raw_phase, f"unmapped:{raw_phase}" if raw_phase else None), distance


def _derive_prediction_segments(records: list[dict[str, Any]], phase_map: dict[str, str],
                                max_gap_ms: int) -> list[dict[str, Any]]:
    segments: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None

    def flush(end_ms: int) -> None:
        nonlocal current
        if current is not None and current["sample_count"] >= 2 and end_ms > current["start_ms"]:
            segments.append({
                "phase": current["phase"], "start_ms": current["start_ms"],
                "end_ms": end_ms, "sample_count": current["sample_count"],
            })
        current = None

    for record in records:
        timestamp = _timestamp(record)
        tracking = record.get("rep_tracking") or {}
        raw_phase = tracking.get("phase")
        label = phase_map.get(raw_phase) if tracking.get("valid") is True and raw_phase else None

        if label is None:
            if current is not None:
                gap = timestamp - current["last_ms"]
                flush(timestamp if 0 < gap <= max_gap_ms else current["last_ms"] + 1)
            continue

        if current is None:
            current = {"phase": label, "start_ms": timestamp,
                       "last_ms": timestamp, "sample_count": 1}
            continue

        gap = timestamp - current["last_ms"]
        if label == current["phase"] and gap <= max_gap_ms:
            current["last_ms"] = timestamp
            current["sample_count"] += 1
            continue

        # A phase transition closes the previous sample-held interval at the
        # new sample timestamp. A temporal gap closes it conservatively.
        flush(timestamp if gap <= max_gap_ms else current["last_ms"] + 1)
        current = {"phase": label, "start_ms": timestamp,
                   "last_ms": timestamp, "sample_count": 1}

    if current is not None:
        flush(current["last_ms"] + 1)
    return segments

def _iou(left: dict[str, Any], right: dict[str, Any]) -> float:
    intersection = max(0, min(left["end_ms"], right["end_ms"]) -
                       max(left["start_ms"], right["start_ms"]))
    union = max(left["end_ms"], right["end_ms"]) - min(left["start_ms"], right["start_ms"])
    return intersection / union if union > 0 else 0.0


def _match_segments(predicted: list[dict[str, Any]], truth: list[dict[str, Any]],
                    iou_threshold: float) -> dict[str, Any]:
    matches = []
    unmatched_predictions = set(range(len(predicted)))
    unmatched_truth = set(range(len(truth)))
    candidates = []
    for pi, pred in enumerate(predicted):
        for ti, actual in enumerate(truth):
            if pred["phase"] == actual["phase"]:
                score = _iou(pred, actual)
                if score >= iou_threshold:
                    candidates.append((score, pi, ti))
    for score, pi, ti in sorted(candidates, reverse=True):
        if pi in unmatched_predictions and ti in unmatched_truth:
            unmatched_predictions.remove(pi)
            unmatched_truth.remove(ti)
            pred, actual = predicted[pi], truth[ti]
            matches.append({
                "phase": pred["phase"], "temporal_iou": score,
                "predicted_start_ms": pred["start_ms"], "ground_truth_start_ms": actual["start_ms"],
                "start_boundary_error_ms": pred["start_ms"] - actual["start_ms"],
                "predicted_end_ms": pred["end_ms"], "ground_truth_end_ms": actual["end_ms"],
                "end_boundary_error_ms": pred["end_ms"] - actual["end_ms"],
            })
    return {
        "threshold": iou_threshold,
        "matched_segments": len(matches),
        "unmatched_predicted_segments": len(unmatched_predictions),
        "unmatched_ground_truth_segments": len(unmatched_truth),
        "mean_temporal_iou": mean(item["temporal_iou"] for item in matches) if matches else None,
        "mean_absolute_start_boundary_error_ms": (
            mean(abs(item["start_boundary_error_ms"]) for item in matches) if matches else None
        ),
        "mean_absolute_end_boundary_error_ms": (
            mean(abs(item["end_boundary_error_ms"]) for item in matches) if matches else None
        ),
        "matches": matches,
    }


def evaluate_phase_records(records: list[dict[str, Any]],
                           annotations: list[dict[str, Any]],
                           phase_map: dict[str, str],
                           max_gap_ms: int = 250,
                           iou_threshold: float = 0.5) -> dict[str, Any]:
    if max_gap_ms < 0:
        raise ValueError("max_gap_ms must be non-negative")
    if not 0 < iou_threshold <= 1:
        raise ValueError("iou_threshold must be in (0, 1]")
    if not phase_map or any(not key or not value for key, value in phase_map.items()):
        raise ValueError("phase_map must contain non-empty state-to-label mappings")
    ordered = _validate_records(records)
    truth = sorted(annotations, key=lambda item: item["start_ms"])
    for previous, current in zip(truth, truth[1:]):
        if current["start_ms"] < previous["end_ms"]:
            raise ValueError("Ground-truth phase intervals must not overlap")

    confusion: dict[str, Counter[str]] = {}
    evaluated = 0
    unavailable = 0
    for record in ordered:
        timestamp = _timestamp(record)
        actual = _ground_truth_at(truth, timestamp)
        if actual is None:
            continue
        predicted, distance = _prediction_at(ordered, timestamp, phase_map, max_gap_ms)
        if predicted is None:
            unavailable += 1
            predicted = "unavailable"
        confusion.setdefault(actual, Counter())[predicted] += 1
        evaluated += 1

    labels = sorted(set(confusion) | {label for row in confusion.values() for label in row})
    matrix = {actual: {pred: confusion.get(actual, Counter()).get(pred, 0)
                       for pred in labels} for actual in labels}
    per_phase = {}
    for label in labels:
        tp = confusion.get(label, Counter()).get(label, 0)
        fp = sum(row.get(label, 0) for actual, row in confusion.items() if actual != label)
        fn = sum(confusion.get(label, Counter()).values()) - tp
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_phase[label] = {"support": tp + fn, "true_positive": tp,
                            "false_positive": fp, "false_negative": fn,
                            "precision": precision, "recall": recall, "f1": f1}

    predicted_segments = _derive_prediction_segments(ordered, phase_map, max_gap_ms)
    interval_report = _match_segments(predicted_segments, truth, iou_threshold)
    correct = sum(confusion.get(label, Counter()).get(label, 0) for label in labels)
    warnings = [
        "The state-to-label mapping is user-supplied; metrics are conditional on that mapping.",
        "Frame-level scores sample predictions at available prediction timestamps inside annotated ground-truth intervals.",
        "Prediction intervals are reconstructed from valid frame snapshots; their final endpoint is approximated as last timestamp + 1 ms.",
        "This evaluator measures phase labels and timing only; it does not validate form quality, injury risk, or clinical safety.",
    ]
    if any(label.startswith("unmapped:") for label in labels):
        warnings.append("Some predicted states have no explicit mapping and are counted as unmapped prediction classes.")
    if not evaluated:
        warnings.append("No prediction timestamps fell inside annotated ground-truth intervals; frame-level metrics are unavailable.")

    return {
        "evaluation_version": "0.1",
        "phase_mapping": phase_map,
        "max_prediction_gap_ms": max_gap_ms,
        "interval_iou_threshold": iou_threshold,
        "frame_level": {
            "evaluated_frames": evaluated,
            "unavailable_prediction_frames": unavailable,
            "accuracy": correct / evaluated if evaluated else None,
            "labels": labels,
            "confusion_matrix_rows_ground_truth_columns_prediction": matrix,
            "per_phase": per_phase,
        },
        "interval_level": {
            "predicted_segment_count": len(predicted_segments),
            "ground_truth_segment_count": len(truth),
            **interval_report,
        },
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate FAIT predicted phases against manual intervals.")
    parser.add_argument("--predictions", required=True, type=Path, help="FAIT JSONL prediction export")
    parser.add_argument("--ground-truth", required=True, type=Path, help="Manual phase interval CSV")
    parser.add_argument("--phase-map", required=True, type=Path,
                        help="JSON object mapping state-machine phases to manual labels")
    parser.add_argument("--max-gap-ms", type=int, default=250)
    parser.add_argument("--iou-threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    try:
        phase_map = json.loads(args.phase_map.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid phase-map JSON: {exc}") from exc
    if not isinstance(phase_map, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in phase_map.items()
    ):
        raise ValueError("Phase map must be a JSON object of string-to-string mappings")

    records = []
    with args.predictions.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL line {line_number}: {exc}") from exc
            if not isinstance(record, dict):
                raise ValueError(f"JSONL line {line_number} must contain an object")
            records.append(record)

    report = evaluate_phase_records(records, load_phase_annotations(args.ground_truth),
                                    phase_map, args.max_gap_ms, args.iou_threshold)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
