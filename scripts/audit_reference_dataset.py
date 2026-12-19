"""Validate linked reference-dataset session records before evaluation.

This is a deterministic file/provenance workflow check. It does not certify
annotation correctness, scientific validity, movement quality, or safety.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from scripts.annotate_reps import load_annotations
from scripts.audit_annotation_reviews import audit_review_csv
from scripts.evaluate_rep_counter_dataset import read_jsonl, validate_participant_splits
from scripts.evaluate_rep_counter import load_ground_truth

REQUIRED_COLUMNS = {
    "session_id", "participant_id", "split", "predictions_path",
    "reviewer_a_path", "reviewer_b_path", "review_summary_path",
    "review_qc_report_path", "ground_truth_path", "protocol_version",
    "consent_status", "license_status", "dataset_owner_approval",
    "approval_reference",
}
PATH_FIELDS = (
    "predictions_path", "reviewer_a_path", "reviewer_b_path",
    "review_summary_path", "review_qc_report_path", "ground_truth_path",
)
SPLITS = {"train", "validation", "test"}


def _load_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Manifest is empty or has no header")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError("Manifest missing columns (required): " + ", ".join(sorted(missing)))
        rows = []
        for line, raw in enumerate(reader, 2):
            row = {key: (value or "").strip() for key, value in raw.items() if key}
            if not any(row.values()):
                continue
            for field in REQUIRED_COLUMNS:
                # Approval references are validated as a blocking governance
                # error below, so incomplete approvals produce a report rather
                # than aborting manifest loading.
                if field == "approval_reference":
                    continue
                if not row.get(field):
                    raise ValueError(f"Manifest line {line}: {field} is required")
            rows.append(row)
    if not rows:
        raise ValueError("Manifest contains no session rows")
    return rows


def _resolve(base: Path, value: str) -> Path:
    candidate = Path(value)
    return candidate if candidate.is_absolute() else (base / candidate).resolve()


def validate_reference_dataset(manifest_path: Path) -> dict[str, Any]:
    rows = _load_manifest(manifest_path)
    base = manifest_path.resolve().parent
    errors: list[str] = []
    warnings: list[str] = []
    seen_sessions: set[str] = set()
    split_rows: list[dict[str, str]] = []
    session_reports: list[dict[str, Any]] = []

    for row in rows:
        sid = row["session_id"]
        if sid in seen_sessions:
            errors.append(f"Duplicate session_id: {sid}")
        seen_sessions.add(sid)
        split = row["split"].lower()
        if split not in SPLITS:
            errors.append(f"Session {sid}: invalid split {row['split']!r}")
        else:
            split_rows.append({"session_id": sid, "participant_id": row["participant_id"], "split": split})
        if not row["participant_id"]:
            errors.append(f"Session {sid}: participant_id is required")
        if not row["protocol_version"]:
            errors.append(f"Session {sid}: protocol_version is required")
        if row["consent_status"].lower() != "documented":
            errors.append(f"Session {sid}: consent_status must be documented in controlled records")
        if row["license_status"].lower() != "cleared":
            errors.append(f"Session {sid}: license_status must be cleared")

        resolved = {field: _resolve(base, row[field]) for field in PATH_FIELDS}
        missing_paths = [str(path) for path in resolved.values() if not path.is_file()]
        if missing_paths:
            errors.append(f"Session {sid}: missing files: " + ", ".join(missing_paths))
            session_reports.append({"session_id": sid, "status": "blocked", "missing_files": missing_paths})
            continue

        try:
            predictions = read_jsonl(resolved["predictions_path"])
            if not predictions:
                errors.append(f"Session {sid}: predictions JSONL contains no records")
            reviewer_a = load_annotations(resolved["reviewer_a_path"])
            reviewer_b = load_annotations(resolved["reviewer_b_path"])
            if not reviewer_a and not reviewer_b:
                errors.append(f"Session {sid}: both independent timestamp annotation files are empty")
            elif not reviewer_a or not reviewer_b:
                errors.append(f"Session {sid}: both independent timestamp annotation files must contain labels")
            load_ground_truth(resolved["ground_truth_path"])
            review_audit = audit_review_csv(resolved["review_summary_path"])
            if review_audit["session_id"] != sid:
                errors.append(f"Session {sid}: review summary session_id does not match manifest")
            if review_audit["status"] != "review_workflow_complete":
                errors.append(f"Session {sid}: review summary is not complete ({review_audit['status']})")
            if review_audit["errors"] or review_audit["warnings"]:
                errors.append(f"Session {sid}: review summary contains errors or warnings")
            qc = json.loads(resolved["review_qc_report_path"].read_text(encoding="utf-8"))
            if qc.get("session_id") != sid:
                errors.append(f"Session {sid}: QC report session_id does not match manifest")
            if qc.get("status") != "review_workflow_complete" or qc.get("errors") or qc.get("warnings"):
                errors.append(f"Session {sid}: QC report is not clean and complete")
            if qc.get("ground_truth_approved") is not False:
                errors.append(f"Session {sid}: QC report must not claim ground-truth approval")
            if row["dataset_owner_approval"].lower() not in {"approved", "pending", "rejected"}:
                errors.append(f"Session {sid}: dataset_owner_approval must be approved, pending, or rejected")
            approval = row["dataset_owner_approval"].lower()
            if approval == "approved" and not row["approval_reference"]:
                errors.append(f"Session {sid}: approval_reference is required for human approval")
            if approval == "rejected":
                errors.append(f"Session {sid}: dataset owner rejected inclusion")
            if approval == "pending":
                warnings.append(f"Session {sid}: awaiting separate dataset-owner approval")
            session_reports.append({
                "session_id": sid, "status": "checks_passed" if not review_audit["errors"] and not review_audit["warnings"] else "blocked",
                "reviewer_a_annotation_count": len(reviewer_a),
                "reviewer_b_annotation_count": len(reviewer_b),
                "ground_truth_approval": "human_approved" if approval == "approved" else approval,
                "automated_ground_truth_approval": False,
            })
        except (ValueError, OSError, json.JSONDecodeError) as exc:
            errors.append(f"Session {sid}: {exc}")
            session_reports.append({"session_id": sid, "status": "blocked", "error": str(exc)})

    if split_rows:
        try:
            validate_participant_splits(split_rows)
        except ValueError as exc:
            errors.append(str(exc))
    split_participants: dict[str, set[str]] = defaultdict(set)
    for row in split_rows:
        split_participants[row["split"]].add(row["participant_id"])
    leakage_summary = {
        participant: sorted(split for split, people in split_participants.items() if participant in people)
        for participant in sorted(set().union(*split_participants.values()) if split_participants else set())
        if sum(participant in people for people in split_participants.values()) > 1
    }
    if leakage_summary:
        errors.append("Participant leakage across splits: " + json.dumps(leakage_summary, ensure_ascii=False))

    if errors:
        status = "blocked"
    elif warnings:
        status = "pending_human_approval"
    else:
        status = "ready_for_evaluation"
    return {
        "manager_version": "0.1", "manifest": str(manifest_path),
        "session_count": len(rows), "participant_count": len({r["participant_id"] for r in rows}),
        "split_participant_counts": {key: len(value) for key, value in sorted(split_participants.items())},
        "participant_split_leakage": leakage_summary,
        "sessions": session_reports, "errors": errors, "warnings": warnings, "status": status,
        "interpretation": (
            "File linkage, annotation workflow, governance metadata, and split checks only. "
            "ready_for_evaluation is an administrative readiness state, not proof of label correctness, "
            "dataset representativeness, statistical adequacy, movement quality, or safety. "
            "Human approval is recorded separately and is never granted by this tool."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate linked FAIT reference-dataset session records.")
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = validate_reference_dataset(args.manifest)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 1 if report["status"] == "blocked" else 0


if __name__ == "__main__":
    raise SystemExit(main())