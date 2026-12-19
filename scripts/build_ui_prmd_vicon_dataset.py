"""Build one sample per UI-PRMD Vicon recording from extracted archives."""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

# Make direct execution from the repository root and from scripts/ reliable.
REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import numpy as np

from src.ingestion.ui_prmd_features import extract_frame_features
from src.ingestion.ui_prmd_vicon import decode_angles, decode_positions, read_ui_prmd_file

PARTICIPANT_PATTERNS = (
    re.compile(r"(?:^|[_-])s(\d+)(?:[_-]|$)", re.IGNORECASE),
    re.compile(r"(?:subject|participant)[_-]?(\d+)", re.IGNORECASE),
)
LABEL_TOKENS = {
    "incorrect_segmented_movements": 1,
    "incorrect": 1,
    "segmented_movements": 0,
    "correct": 0,
}


def infer_label(path: Path) -> int:
    # Accept common archive naming variants: underscores, spaces, or hyphens.
    parts = [re.sub(r"[^a-z0-9]+", "_", part.lower()).strip("_") for part in path.parts]
    if any("incorrect" in part and "segment" in part for part in parts):
        return 1
    if any("segment" in part and "incorrect" not in part for part in parts):
        return 0
    if "correct" in parts:
        return 0
    raise ValueError(f"Cannot infer source class from directory path: {path}")


def infer_participant(path: Path) -> str:
    text = "_".join(path.parts)
    for pattern in PARTICIPANT_PATTERNS:
        match = pattern.search(text)
        if match:
            return f"subject_{int(match.group(1)):02d}"
    raise ValueError(
        f"Cannot infer participant ID from {path.name}. "
        "Expected a token like s01 or subject_01; do not guess participant identity."
    )


def aggregate_recording(frame_rows: list[dict]) -> dict[str, float]:
    """Summarize a recording as one sample; never treat adjacent frames as subjects."""
    if not frame_rows:
        raise ValueError("recording contains no feature frames")
    excluded = {"frame_index", "timestamp_ms_nominal"}
    keys = [key for key in frame_rows[0] if key not in excluded]
    matrix = np.asarray([[float(row[key]) for key in keys] for row in frame_rows], dtype=float)
    if not np.isfinite(matrix).all():
        raise ValueError("non-finite feature encountered")
    result: dict[str, float] = {}
    for index, key in enumerate(keys):
        values = matrix[:, index]
        stats = {
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
            "median": float(np.median(values)),
            "q10": float(np.quantile(values, 0.10)),
            "q90": float(np.quantile(values, 0.90)),
            "range": float(np.ptp(values)),
            "delta": float(values[-1] - values[0]),
        }
        for stat, value in stats.items():
            result[f"{key}__{stat}"] = value
    result["recording_frame_count"] = float(len(frame_rows))
    return result


def find_pairs(root: Path) -> list[tuple[Path, Path]]:
    positions = sorted(root.rglob("*_positions.txt"))
    pairs: list[tuple[Path, Path]] = []
    for pos in positions:
        # UI-PRMD archives can contain both Vicon and Kinect; use Vicon only.
        if "kinect" in str(pos).lower():
            continue
        angle = pos.with_name(pos.name.replace("_positions.txt", "_angles.txt"))
        if not angle.is_file():
            continue
        # Only accept paths whose parent hierarchy explicitly encodes a source class.
        infer_label(pos)
        infer_participant(pos)
        pairs.append((pos, angle))
    return pairs


def build_dataset(root: Path, output_dir: Path) -> dict:
    pairs = find_pairs(root)
    if not pairs:
        raise ValueError(
            f"No paired *_positions.txt / *_angles.txt Vicon files found under {root}. "
            "Check that both archives are extracted and the root contains the "
            "segmented_movements and incorrect_segmented_movements folders."
        )

    records: list[dict] = []
    skipped: list[dict] = []
    for pos_path, angle_path in pairs:
        try:
            label = infer_label(pos_path)
            participant = infer_participant(pos_path)
            pos = decode_positions(read_ui_prmd_file(pos_path))
            ang = decode_angles(read_ui_prmd_file(angle_path))
            frames = extract_frame_features(pos, ang)
            features = aggregate_recording(frames)
            record_id = pos_path.name.removesuffix("_positions.txt")
            records.append({
                "recording_id": record_id,
                "participant_id": participant,
                "label": label,
                "label_name": "source_incorrect" if label else "source_segmented",
                "source_file": str(pos_path.relative_to(root)),
                **features,
            })
        except Exception as exc:
            skipped.append({"file": str(pos_path), "reason": str(exc)})

    if not records:
        raise ValueError("All discovered recordings failed parsing; no dataset was written.")
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "ui_prmd_vicon_recordings.csv"
    fields = list(records[0])
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)

    participants_by_label = {
        "source_segmented": sorted({r["participant_id"] for r in records if r["label"] == 0}),
        "source_incorrect": sorted({r["participant_id"] for r in records if r["label"] == 1}),
    }
    summary = {
        "dataset": "UI-PRMD",
        "sensor": "Vicon",
        "sample_unit": "one segmented recording, aggregated over its frames",
        "records_written": len(records),
        "records_skipped": len(skipped),
        "feature_count": len(fields) - 5,
        "class_counts": {
            "source_segmented": sum(r["label"] == 0 for r in records),
            "source_incorrect": sum(r["label"] == 1 for r in records),
        },
        "participant_count": len({r["participant_id"] for r in records}),
        "participants_by_label": participants_by_label,
        "csv_path": str(csv_path),
        "skipped": skipped,
        "label_semantics": (
            "Coarse source-directory distinction only; not a fine-grained error label, "
            "clinical diagnosis, or verified form verdict."
        ),
        "training_warning": (
            "Use participant-grouped splits. Do not randomly split recordings or frames."
        ),
    }
    (output_dir / "ui_prmd_vicon_dataset_audit.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path,
                        help="Common extracted root containing both source folders")
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/ui_prmd_dataset"))
    args = parser.parse_args()
    print(json.dumps(build_dataset(args.root, args.output_dir), indent=2))


if __name__ == "__main__":
    main()
