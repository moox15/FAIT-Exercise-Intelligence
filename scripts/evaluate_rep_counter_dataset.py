"""Evaluate rep-counter performance across a manifest of annotated sessions."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from typing import Any

from scripts.evaluate_rep_counter import evaluate_records, load_ground_truth


REQUIRED_COLUMNS = {
    "session_id", "participant_id", "predictions_path",
    "ground_truth_path", "split",
}


def load_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Manifest CSV is empty or has no header")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError("Manifest missing required columns: " + ", ".join(sorted(missing)))
        rows = []
        seen_sessions: set[str] = set()
        for line_number, raw in enumerate(reader, 2):
            row = {key: (value or "").strip() for key, value in raw.items() if key}
            if not any(row.values()):
                continue
            for key in REQUIRED_COLUMNS:
                if not row.get(key):
                    raise ValueError(f"Manifest line {line_number}: {key} is required")
            session_id = row["session_id"]
            if session_id in seen_sessions:
                raise ValueError(f"Duplicate session_id: {session_id}")
            seen_sessions.add(session_id)
            rows.append(row)
    if not rows:
        raise ValueError("Manifest contains no session rows")
    return rows


def validate_participant_splits(rows: list[dict[str, str]]) -> None:
    participant_splits: dict[str, set[str]] = {}
    for row in rows:
        split = row["split"].lower()
        if split not in {"train", "validation", "test"}:
            raise ValueError(
                f"Session {row['session_id']}: split must be train, validation, or test"
            )
        participant_splits.setdefault(row["participant_id"], set()).add(split)
    leakage = {
        participant: sorted(splits)
        for participant, splits in participant_splits.items()
        if len(splits) > 1
    }
    if leakage:
        details = "; ".join(f"{p}: {', '.join(s)}" for p, s in sorted(leakage.items()))
        raise ValueError("Participant leakage across splits detected: " + details)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    records = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}, line {line_number}: invalid JSON: {exc}") from exc
            if not isinstance(value, dict):
                raise ValueError(f"{path}, line {line_number}: each JSONL record must be an object")
            records.append(value)
    return records


def _resolve(base: Path, value: str) -> Path:
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (base / candidate).resolve()


def evaluate_dataset(manifest_path: Path, tolerance_ms: int = 750) -> dict[str, Any]:
    if tolerance_ms < 0:
        raise ValueError("tolerance_ms must be non-negative")
    rows = load_manifest(manifest_path)
    validate_participant_splits(rows)
    base = manifest_path.resolve().parent
    sessions = []
    totals = {
        "true_positives": 0, "false_positives": 0, "false_negatives": 0,
        "predicted_rep_count": 0, "ground_truth_rep_count": 0,
        "total_frames": 0, "valid_tracking_frames": 0,
    }
    timing_errors: list[int] = []
    for row in rows:
        predictions_path = _resolve(base, row["predictions_path"])
        ground_truth_path = _resolve(base, row["ground_truth_path"])
        for required_path in (predictions_path, ground_truth_path):
            if not required_path.is_file():
                raise FileNotFoundError(
                    f"Session {row['session_id']}: file not found: {required_path}"
                )
        metrics = evaluate_records(
            read_jsonl(predictions_path),
            load_ground_truth(ground_truth_path),
            tolerance_ms,
        )
        session = {
            "session_id": row["session_id"],
            "participant_id": row["participant_id"],
            "split": row["split"].lower(),
            "camera_view": row.get("camera_view", ""),
            "fps": row.get("fps", ""),
            "metrics": metrics,
        }
        sessions.append(session)
        for key in totals:
            totals[key] += metrics[key]
        timing_errors.extend(abs(match["error_ms"]) for match in metrics["matches"])

    tp, fp, fn = (totals[k] for k in (
        "true_positives", "false_positives", "false_negatives"
    ))
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    total_frames = totals["total_frames"]
    aggregate = {
        **totals,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "count_error": totals["predicted_rep_count"] - totals["ground_truth_rep_count"],
        "absolute_count_error": abs(
            totals["predicted_rep_count"] - totals["ground_truth_rep_count"]
        ),
        "mean_absolute_event_timing_error_ms": mean(timing_errors) if timing_errors else None,
        "tracking_valid_frame_ratio": (
            totals["valid_tracking_frames"] / total_frames if total_frames else 0.0
        ),
    }
    macro = {
        key: mean(session["metrics"][key] for session in sessions)
        for key in ("precision", "recall", "f1", "absolute_count_error",
                    "tracking_valid_frame_ratio")
    }
    return {
        "evaluation_version": "0.1",
        "manifest": str(manifest_path),
        "session_count": len(sessions),
        "participant_count": len({row["participant_id"] for row in rows}),
        "matching_tolerance_ms": tolerance_ms,
        "aggregate_micro": aggregate,
        "aggregate_macro_session_average": macro,
        "sessions": sessions,
        "warning": (
            "Offline repetition-event evaluation only. It does not validate pose accuracy, "
            "movement quality, injury risk, or coaching advice. Keep the test split held out "
            "until all thresholds and design choices are finalized."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Evaluate FAIT rep-counter predictions across multiple sessions."
    )
    parser.add_argument("--manifest", required=True, type=Path, help="Dataset manifest CSV")
    parser.add_argument("--tolerance-ms", type=int, default=750)
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON report path")
    args = parser.parse_args()
    report = evaluate_dataset(args.manifest, args.tolerance_ms)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
