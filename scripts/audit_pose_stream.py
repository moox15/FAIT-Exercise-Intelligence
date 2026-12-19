"""Run a descriptive temporal-quality audit on canonical pose JSONL."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.ingestion.temporal_quality import audit_pose_stream


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit temporal continuity and landmark coverage in canonical pose JSONL.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expected-fps", type=float, help="Optional source FPS; do not set for unknown/VFR sources.")
    parser.add_argument("--fps-tolerance-ratio", type=float, default=0.20)
    parser.add_argument("--max-gap-ms", type=float, help="Optional application-defined maximum timestamp interval.")
    parser.add_argument("--expected-landmarks", help="Optional comma-separated expected landmark names.")
    parser.add_argument("--minimum-landmark-coverage", type=float, help="Optional threshold from 0 to 1.")
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    records = []
    with args.input.open("r", encoding="utf-8") as source:
        for line_number, line in enumerate(source, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                parser.error(f"invalid JSON on line {line_number}: {exc}")
    expected = None
    if args.expected_landmarks:
        expected = [name.strip() for name in args.expected_landmarks.split(",") if name.strip()]
        if not expected:
            parser.error("--expected-landmarks did not contain any names")
    report = audit_pose_stream(
        records,
        expected_fps=args.expected_fps,
        fps_tolerance_ratio=args.fps_tolerance_ratio,
        max_gap_ms=args.max_gap_ms,
        expected_landmarks=expected,
        minimum_landmark_coverage=args.minimum_landmark_coverage,
    )
    rendered = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
