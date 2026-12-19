"""Audit two-reviewer squat annotation review records for completeness.

This checks review workflow metadata only. It does not decide whether a movement
is correct, safe, or biomechanically valid, and never approves ground truth.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {
    "session_id", "rep_index", "reviewer_a_id", "reviewer_b_id",
    "protocol_version", "clip_quality_a", "clip_quality_b",
    "assessability_a", "assessability_b", "rep_completeness_a",
    "rep_completeness_b", "phase_annotation_status_a",
    "phase_annotation_status_b", "adjudication_status",
    "observable_notes", "uncertainty_reason", "adjudication_notes",
}
ENUMS = {
    "clip_quality_a": {"usable", "limited", "unusable"},
    "clip_quality_b": {"usable", "limited", "unusable"},
    "assessability_a": {"assessable", "partially_assessable", "not_assessable"},
    "assessability_b": {"assessable", "partially_assessable", "not_assessable"},
    "rep_completeness_a": {"complete", "partial", "unclear", "not_applicable"},
    "rep_completeness_b": {"complete", "partial", "unclear", "not_applicable"},
    "phase_annotation_status_a": {"complete", "partial", "unclear", "not_annotated"},
    "phase_annotation_status_b": {"complete", "partial", "unclear", "not_annotated"},
    "adjudication_status": {"not_required", "pending", "resolved"},
}
COMPARISON_PAIRS = (
    ("clip_quality_a", "clip_quality_b"),
    ("assessability_a", "assessability_b"),
    ("rep_completeness_a", "rep_completeness_b"),
    ("phase_annotation_status_a", "phase_annotation_status_b"),
)


def audit_review_csv(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Review CSV is empty or has no header")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError("Review CSV missing columns: " + ", ".join(sorted(missing)))
        rows = []
        for line, raw in enumerate(reader, 2):
            row = {key: (value or "").strip() for key, value in raw.items() if key}
            if not any(row.values()):
                continue
            row["_line"] = line
            rows.append(row)
    if not rows:
        raise ValueError("Review CSV contains no review rows")

    errors: list[str] = []
    warnings: list[str] = []
    session_ids = {row["session_id"] for row in rows if row["session_id"]}
    if len(session_ids) != 1:
        errors.append("Each report file must contain exactly one non-empty session_id.")
    rep_indexes: list[int] = []
    seen: set[int] = set()
    unresolved: list[int] = []
    disagreement_reps: list[int] = []
    uncertain_reps: list[int] = []
    uncertain_pending_reps: list[int] = []
    for row in rows:
        line = row["_line"]
        try:
            rep_index = int(row["rep_index"])
            if rep_index < 1:
                raise ValueError
        except ValueError:
            errors.append(f"Line {line}: rep_index must be a positive integer.")
            continue
        if rep_index in seen:
            errors.append(f"Line {line}: duplicate rep_index {rep_index}.")
        seen.add(rep_index)
        rep_indexes.append(rep_index)

        if not row["reviewer_a_id"] or not row["reviewer_b_id"]:
            errors.append(f"Rep {rep_index}: both reviewer IDs are required.")
        elif row["reviewer_a_id"] == row["reviewer_b_id"]:
            errors.append(f"Rep {rep_index}: reviewers must be independent and have distinct IDs.")
        if not row["protocol_version"]:
            errors.append(f"Rep {rep_index}: protocol_version is required.")

        for field, allowed in ENUMS.items():
            value = row[field]
            if value not in allowed:
                errors.append(
                    f"Rep {rep_index}: {field} must be one of {', '.join(sorted(allowed))}."
                )

        differences = [
            f"{left}/{right}" for left, right in COMPARISON_PAIRS
            if row[left] and row[right] and row[left] != row[right]
        ]
        if differences:
            disagreement_reps.append(rep_index)
            if row["adjudication_status"] != "resolved":
                unresolved.append(rep_index)
            elif not row["adjudication_notes"]:
                errors.append(
                    f"Rep {rep_index}: adjudication_notes are required after reviewer disagreement."
                )
        elif row["adjudication_status"] == "pending":
            unresolved.append(rep_index)
        elif row["adjudication_status"] == "resolved" and not row["adjudication_notes"]:
            errors.append(
                f"Rep {rep_index}: adjudication_notes are required when status is resolved."
            )

        uncertain = any(
            row[field] in {"limited", "unusable", "partially_assessable",
                           "not_assessable", "partial", "unclear", "not_annotated"}
            for field in (
                "clip_quality_a", "clip_quality_b", "assessability_a",
                "assessability_b", "rep_completeness_a", "rep_completeness_b",
                "phase_annotation_status_a", "phase_annotation_status_b",
            )
        )
        if uncertain:
            uncertain_reps.append(rep_index)
            if row["adjudication_status"] != "resolved":
                uncertain_pending_reps.append(rep_index)
            if not row["uncertainty_reason"]:
                errors.append(
                    f"Rep {rep_index}: uncertainty_reason is required for limited, partial, unclear, or unassessable reviews."
                )

    if unresolved:
        warnings.append(
            "Adjudication remains unresolved for rep(s): "
            + ", ".join(str(value) for value in sorted(set(unresolved)))
        )
    if uncertain_pending_reps:
        warnings.append(
            "Rep(s) with uncertainty or limited assessability still requiring adjudication: "
            + ", ".join(str(value) for value in sorted(set(uncertain_pending_reps)))
        )
    if not errors and not warnings:
        status = "review_workflow_complete"
    elif errors:
        status = "error"
    else:
        status = "review_required"

    return {
        "audit_version": "0.1",
        "session_id": next(iter(session_ids)) if len(session_ids) == 1 else None,
        "rep_count": len(rep_indexes),
        "rep_indexes": sorted(rep_indexes),
        "reviewer_disagreement_count": len(disagreement_reps),
        "disagreement_rep_indexes": sorted(disagreement_reps),
        "uncertain_rep_indexes": sorted(uncertain_reps),
        "unresolved_adjudication_rep_indexes": sorted(set(unresolved)),
        "errors": errors,
        "warnings": warnings,
        "status": status,
        "ground_truth_approved": False,
        "interpretation": (
            "Workflow completeness only. This report does not establish annotation "
            "correctness, movement quality, safety, or biomechanical validity. "
            "A human data owner must separately approve dataset inclusion."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit two-reviewer squat annotation review records."
    )
    parser.add_argument("--review-csv", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = audit_review_csv(args.review_csv)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
