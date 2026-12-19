"""Audit dataset manifest completeness, participant splits, and capture-condition coverage."""
from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REQUIRED_COLUMNS = {"session_id", "participant_id", "predictions_path", "ground_truth_path", "split"}
COVERAGE_FIELDS = (
    "camera_view", "occlusion_level", "lighting", "clothing",
    "consent_status", "source", "license_status", "annotation_status",
)
SPLITS = {"train", "validation", "test"}


def load_rows(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Manifest CSV is empty or has no header")
        missing = REQUIRED_COLUMNS - set(reader.fieldnames)
        if missing:
            raise ValueError("Manifest missing required columns: " + ", ".join(sorted(missing)))
        rows = []
        for line_number, raw in enumerate(reader, 2):
            row = {key: (value or "").strip() for key, value in raw.items() if key}
            if not any(row.values()):
                continue
            for key in REQUIRED_COLUMNS:
                if not row.get(key):
                    raise ValueError(f"Manifest line {line_number}: {key} is required")
            rows.append(row)
    if not rows:
        raise ValueError("Manifest contains no session rows")
    return rows, list(reader.fieldnames)


def _counts(rows: list[dict[str, str]], field: str) -> dict[str, int]:
    values = []
    for row in rows:
        value = row.get(field, "").strip()
        values.append(value if value else "UNSPECIFIED")
    return dict(sorted(Counter(values).items()))


def audit_manifest(path: Path, minimum_test_participants: int = 3) -> dict[str, Any]:
    if minimum_test_participants < 1:
        raise ValueError("minimum_test_participants must be >= 1")
    rows, columns = load_rows(path)
    warnings: list[str] = []
    errors: list[str] = []

    session_ids = [row["session_id"] for row in rows]
    duplicates = sorted(value for value, count in Counter(session_ids).items() if count > 1)
    if duplicates:
        errors.append("Duplicate session IDs: " + ", ".join(duplicates))

    participant_splits: dict[str, set[str]] = defaultdict(set)
    split_sessions: Counter[str] = Counter()
    split_participants: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        split = row["split"].lower()
        if split not in SPLITS:
            errors.append(f"Session {row['session_id']}: invalid split {row['split']!r}")
            continue
        participant_splits[row["participant_id"]].add(split)
        split_sessions[split] += 1
        split_participants[split].add(row["participant_id"])

    leakage = {
        participant: sorted(splits)
        for participant, splits in participant_splits.items()
        if len(splits) > 1
    }
    if leakage:
        details = "; ".join(f"{p} ({', '.join(s)})" for p, s in sorted(leakage.items()))
        errors.append("Participant leakage across splits: " + details)

    for field in COVERAGE_FIELDS:
        if field not in columns:
            warnings.append(f"Manifest has no '{field}' column; this coverage dimension cannot be audited.")
        missing_count = sum(not row.get(field, "").strip() for row in rows)
        if field in columns and missing_count:
            warnings.append(f"{field}: {missing_count}/{len(rows)} sessions are unspecified.")

    fps_invalid = []
    if "fps" in columns:
        for row in rows:
            raw = row.get("fps", "")
            if not raw:
                continue
            try:
                fps = float(raw)
                if fps <= 0:
                    raise ValueError
            except ValueError:
                fps_invalid.append(row["session_id"])
    else:
        warnings.append("Manifest has no 'fps' column; frame-rate coverage cannot be audited.")
    if fps_invalid:
        errors.append("Invalid non-positive or non-numeric FPS for sessions: " + ", ".join(fps_invalid))

    test_count = len(split_participants.get("test", set()))
    if test_count == 0:
        warnings.append("No test participants are assigned.")
    elif test_count < minimum_test_participants:
        warnings.append(
            f"Only {test_count} test participant(s); below the configured review threshold "
            f"of {minimum_test_participants}. This is a warning, not a statistical adequacy test."
        )

    if len(participant_splits) < 3:
        warnings.append(
            "Fewer than 3 unique participants are represented. Do not interpret metrics "
            "as evidence of broad generalization."
        )

    coverage = {field: _counts(rows, field) for field in COVERAGE_FIELDS if field in columns}
    split_summary = {
        split: {
            "sessions": split_sessions.get(split, 0),
            "participants": len(split_participants.get(split, set())),
        }
        for split in ("train", "validation", "test")
    }
    return {
        "audit_version": "0.1",
        "manifest": str(path),
        "session_count": len(rows),
        "participant_count": len({row["participant_id"] for row in rows}),
        "split_summary": split_summary,
        "capture_condition_coverage": coverage,
        "fps": {
            "provided": sum(bool(row.get("fps", "").strip()) for row in rows),
            "missing": sum(not row.get("fps", "").strip() for row in rows),
            "invalid_session_ids": fps_invalid,
        },
        "participant_split_leakage": leakage,
        "errors": errors,
        "warnings": warnings,
        "status": "error" if errors else ("review_required" if warnings else "metadata_complete"),
        "interpretation": (
            "This is a metadata and split-integrity audit only. It does not inspect video quality, "
            "verify consent or licenses, establish dataset representativeness, or prove statistical "
            "power. Values are self-reported manifest metadata."
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit FAIT dataset manifest completeness and coverage."
    )
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--minimum-test-participants", type=int, default=3)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    report = audit_manifest(args.manifest, args.minimum_test_participants)
    rendered = json.dumps(report, indent=2, ensure_ascii=False)
    print(rendered)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
