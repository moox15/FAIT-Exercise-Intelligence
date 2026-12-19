"""Extract evidence-preserving frame features from paired UI-PRMD Vicon files."""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from src.ingestion.ui_prmd_vicon import (
    FRAME_RATE_HZ,
    VICON_ANGLE_JOINTS,
    VICON_POSITION_MARKERS,
    decode_angles,
    decode_positions,
    inspect_pair,
    read_ui_prmd_file,
)


def _distance(a: dict, b: dict) -> float:
    return math.sqrt(sum((a[axis] - b[axis]) ** 2 for axis in ("x_mm", "y_mm", "z_mm")))


def extract_frame_features(position_frames: list[dict], angle_frames: list[dict]) -> list[dict]:
    """Create raw-coordinate, Euler-component, distance, and velocity features.

    No anatomical joint angles, quality labels, or correct/incorrect predictions
    are inferred. Axis names are kept as x/y/z because global axis semantics
    are not assumed here.
    """
    if len(position_frames) != len(angle_frames):
        raise ValueError("position and angle frame counts must match")
    if not position_frames:
        raise ValueError("at least one frame is required")

    output: list[dict] = []
    previous: dict[str, dict] | None = None
    dt = 1.0 / FRAME_RATE_HZ

    for pos_frame, angle_frame in zip(position_frames, angle_frames):
        if pos_frame["frame_index"] != angle_frame["frame_index"]:
            raise ValueError("position and angle frame indices must match")
        frame_index = pos_frame["frame_index"]
        markers = pos_frame["markers"]
        joints = angle_frame["joints"]
        row: dict[str, float | int] = {
            "frame_index": frame_index,
            "timestamp_ms_nominal": pos_frame["timestamp_ms"],
        }

        for marker in VICON_POSITION_MARKERS:
            point = markers[marker]
            for axis in ("x", "y", "z"):
                value = point[f"{axis}_mm"]
                row[f"marker_{marker}_{axis}_mm"] = value
                if previous is None:
                    velocity = 0.0
                else:
                    velocity = (value - previous[marker][f"{axis}_mm"]) / dt
                row[f"marker_{marker}_{axis}_velocity_mm_s"] = velocity

        for joint in VICON_ANGLE_JOINTS:
            for axis in ("y", "x", "z"):
                row[f"euler_{joint}_{axis}_deg"] = joints[joint][f"{axis}_deg"]

        # Marker-to-marker distances are geometric descriptors, not joint angles.
        for side in ("L", "R"):
            row[f"{side}_knee_to_ankle_marker_distance_mm"] = _distance(
                markers[f"{side}KNE"], markers[f"{side}ANK"]
            )
            row[f"{side}_ankle_to_heel_marker_distance_mm"] = _distance(
                markers[f"{side}ANK"], markers[f"{side}HEE"]
            )
            row[f"{side}_heel_to_toe_marker_distance_mm"] = _distance(
                markers[f"{side}HEE"], markers[f"{side}TOE"]
            )
        row["left_right_knee_marker_distance_mm"] = _distance(markers["LKNE"], markers["RKNE"])
        row["left_right_ankle_marker_distance_mm"] = _distance(markers["LANK"], markers["RANK"])

        output.append(row)
        previous = markers

    return output


def write_features_csv(rows: list[dict], path: Path) -> None:
    if not rows:
        raise ValueError("no features to write")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def process_pair(positions_path: Path, angles_path: Path, output_dir: Path) -> dict:
    metadata = inspect_pair(positions_path, angles_path)
    positions = decode_positions(read_ui_prmd_file(positions_path))
    angles = decode_angles(read_ui_prmd_file(angles_path))
    features = extract_frame_features(positions, angles)

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = positions_path.name.replace("_positions.txt", "")
    if stem == positions_path.name:
        stem = positions_path.stem
    csv_path = output_dir / f"{stem}_vicon_features.csv"
    json_path = output_dir / f"{stem}_vicon_summary.json"
    write_features_csv(features, csv_path)

    summary = {
        **metadata,
        "feature_rows": len(features),
        "feature_count": len(features[0]) - 2,
        "feature_csv": str(csv_path),
        "assessment_label": "not_assigned",
        "training_eligible": False,
        "notes": [
            "Euler components are preserved as source measurements.",
            "Marker distances and velocities are geometric descriptors only.",
            "No correct/incorrect label or anatomical joint angle was inferred.",
        ],
    }
    json_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--positions", required=True, type=Path)
    parser.add_argument("--angles", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/ui_prmd"))
    args = parser.parse_args()
    summary = process_pair(args.positions, args.angles, args.output_dir)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
