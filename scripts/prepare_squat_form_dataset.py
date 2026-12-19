"""Prepare a human-adjudicated squat annotation index for later model work.

This script does not train a model or verify biomechanical truth. It filters
records through provenance/review checks and enforces participant-level splits.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.dataset.annotation_review import audit_rep_annotation


def prepare_dataset(input_path: Path, output_path: Path, report_path: Path) -> dict[str, Any]:
    records = []
    for line_number, line in enumerate(input_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at line {line_number}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"Line {line_number} must be a JSON object")
        records.append(record)
    if not records:
        raise ValueError("No annotation records found")

    seen_reps: set[tuple[str, int]] = set()
    participant_splits: dict[str, set[str]] = defaultdict(set)
    eligible: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for index, record in enumerate(records, 1):
        audit = audit_rep_annotation(record)
        participant = str(record.get("participant_id") or "")
        split = str(record.get("split") or "")
        if participant and split:
            participant_splits[participant].add(split)
        try:
            key = (str(record.get("session_id") or ""), int(record.get("rep_index")))
        except (TypeError, ValueError):
            key = (str(record.get("session_id") or ""), -1)
        if key in seen_reps:
            audit["training_eligible"] = False
            audit["adjudicated_label"] = None
            audit["blockers"].append("duplicate_session_rep_key")
        seen_reps.add(key)
        item = {"record_index": index, **audit}
        if audit["training_eligible"]:
            eligible.append({**record, "dataset_gate": "metadata_pass_only"})
        else:
            rejected.append(item)

    leakage = {
        participant: sorted(splits)
        for participant, splits in participant_splits.items()
        if len(splits) > 1
    }
    if leakage:
        for record in eligible:
            rejected.append({
                "session_id": record.get("session_id"),
                "rep_index": record.get("rep_index"),
                "training_eligible": False,
                "adjudicated_label": None,
                "blockers": ["participant_split_leakage"],
            })
        eligible = []

    report = {
        "schema_version": "fait_squat_training_index_audit_v1",
        "input_path": str(input_path),
        "record_count": len(records),
        "eligible_record_count": len(eligible),
        "rejected_record_count": len(rejected),
        "participant_count": len(participant_splits),
        "participant_split_leakage": leakage,
        "eligible_by_split": {
            split: sum(record.get("split") == split for record in eligible)
            for split in ("train", "validation", "test")
        },
        "eligible_by_label": {
            label: sum(record.get("adjudicated_label") == label for record in eligible)
            for label in ("correct", "needs_correction", "cannot_assess")
        },
        "rejected": rejected,
        "status": "blocked" if leakage else ("metadata_gate_passed" if eligible else "no_eligible_records"),
        "interpretation": (
            "Metadata eligibility only. This does not prove label correctness, reviewer competence, "
            "dataset representativeness, or model validity. cannot_assess is retained in the audit "
            "but must not be used as a binary correct-vs-needs-correction class."
        ),
        "model_training_performed": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        "".join(json.dumps(item, ensure_ascii=False) + "\n" for item in eligible),
        encoding="utf-8",
    )
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Filter adjudicated squat records and audit participant splits.")
    parser.add_argument("--input", required=True, type=Path, help="JSONL with one reviewed rep record per line")
    parser.add_argument("--output", required=True, type=Path, help="Output JSONL containing metadata-eligible records")
    parser.add_argument("--report", required=True, type=Path, help="Audit report JSON path")
    args = parser.parse_args()
    report = prepare_dataset(args.input, args.output, args.report)
    print(json.dumps({key: report[key] for key in (
        "record_count", "eligible_record_count", "rejected_record_count",
        "participant_split_leakage", "eligible_by_split", "status",
    )}, ensure_ascii=False, indent=2))
    return 1 if report["status"] != "metadata_gate_passed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
