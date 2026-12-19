"""Convert explicitly described pose JSONL records to FAIT canonical v1."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.ingestion.pose_records import normalize_jsonl


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate and normalize pose JSONL into FAIT canonical schema.")
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--model-version", required=True)
    parser.add_argument("--coordinate-space", required=True, help="Explicit source coordinate system; never inferred.")
    parser.add_argument("--units", required=True, help="Explicit coordinate units; e.g. normalized, meter, pixel.")
    parser.add_argument("--landmark-schema", required=True, help="Explicit source skeleton/schema identifier.")
    args = parser.parse_args()
    if not args.input.is_file():
        parser.error(f"input file does not exist: {args.input}")
    metadata = {
        "session_id": args.session_id, "provider": args.provider,
        "model_version": args.model_version, "coordinate_space": args.coordinate_space,
        "units": args.units, "landmark_schema": args.landmark_schema,
    }
    report = normalize_jsonl(args.input, args.output, metadata)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())