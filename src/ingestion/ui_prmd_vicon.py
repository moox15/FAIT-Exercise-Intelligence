"""UI-PRMD Vicon parser for the 39-marker / 39-joint tabular files.

Source convention: Vakanski et al. (2018), Table 2. Position triplets are
Cartesian XYZ in millimetres. Angle triplets are Euler YXZ in degrees.
This module preserves source values and does not derive anatomical joint angles.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Iterable

VICON_POSITION_MARKERS = (
    "LFHD", "RFHD", "LBHD", "RBHD", "C7", "T10", "CLAV", "STRN", "RBAK",
    "LSHO", "LUPA", "LELB", "LFRM", "LWRA", "LWRB", "LFIN", "RSHO",
    "RUPA", "RELB", "RFRM", "RWRA", "RWRB", "RFIN", "LASI", "RASI",
    "LPSI", "RPSI", "LTHI", "LKNE", "LTIB", "LANK", "LHEE", "LTOE",
    "RTHI", "RKNE", "RTIB", "RANK", "RHEE", "RTOE",
)

VICON_ANGLE_JOINTS = (
    "Head", "LeftHead", "RightHead", "LeftNeck", "RightNeck",
    "LeftClavicle", "RightClavicle", "Thorax", "LeftThorax", "RightThorax",
    "Pelvis", "LeftPelvis", "RightPelvis", "LeftHip", "RightHip",
    "LeftFemur", "RightFemur", "LeftKnee", "RightKnee", "LeftTibia",
    "RightTibia", "LeftAnkle", "RightAnkle", "LeftFoot", "RightFoot",
    "LeftToe", "RightToe", "LeftShoulder", "RightShoulder", "LeftElbow",
    "RightElbow", "LeftRadius", "RightRadius", "LeftWrist", "RightWrist",
    "LeftUpperHand", "RightUpperHand", "LeftHand", "RightHand",
)

FRAME_RATE_HZ = 100
VALUES_PER_FRAME = 117


def read_ui_prmd_file(path: str | Path) -> list[list[float]]:
    """Read comma-delimited UI-PRMD text; require exactly 117 finite values/row."""
    import math

    rows: list[list[float]] = []
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        for line_number, row in enumerate(csv.reader(handle), 1):
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) != VALUES_PER_FRAME:
                raise ValueError(
                    f"{path}:{line_number}: expected {VALUES_PER_FRAME} values, got {len(row)}"
                )
            try:
                values = [float(cell.strip()) for cell in row]
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: non-numeric value") from exc
            if not all(math.isfinite(value) for value in values):
                raise ValueError(f"{path}:{line_number}: values must be finite")
            rows.append(values)
    if not rows:
        raise ValueError(f"{path}: no frame rows found")
    return rows


def decode_positions(rows: Iterable[list[float]]) -> list[dict]:
    """Decode each frame into named Vicon marker XYZ positions (millimetres)."""
    decoded = []
    for frame_index, row in enumerate(rows):
        if len(row) != VALUES_PER_FRAME:
            raise ValueError(f"frame {frame_index}: expected 117 values")
        markers = {}
        for index, name in enumerate(VICON_POSITION_MARKERS):
            x, y, z = row[index * 3:index * 3 + 3]
            markers[name] = {"x_mm": x, "y_mm": y, "z_mm": z}
        decoded.append({
            "frame_index": frame_index,
            "timestamp_ms": round(frame_index * 1000 / FRAME_RATE_HZ),
            "markers": markers,
        })
    return decoded


def decode_angles(rows: Iterable[list[float]]) -> list[dict]:
    """Decode each frame into named Y-X-Z Euler triplets (degrees)."""
    decoded = []
    for frame_index, row in enumerate(rows):
        if len(row) != VALUES_PER_FRAME:
            raise ValueError(f"frame {frame_index}: expected 117 values")
        joints = {}
        for index, name in enumerate(VICON_ANGLE_JOINTS):
            y, x, z = row[index * 3:index * 3 + 3]
            joints[name] = {"y_deg": y, "x_deg": x, "z_deg": z}
        decoded.append({
            "frame_index": frame_index,
            "timestamp_ms": round(frame_index * 1000 / FRAME_RATE_HZ),
            "joints": joints,
        })
    return decoded


def inspect_pair(positions_path: str | Path, angles_path: str | Path) -> dict:
    """Validate paired Vicon files and return a compact provenance summary."""
    positions = read_ui_prmd_file(positions_path)
    angles = read_ui_prmd_file(angles_path)
    if len(positions) != len(angles):
        raise ValueError(
            f"frame count mismatch: positions={len(positions)}, angles={len(angles)}"
        )
    return {
        "dataset": "UI-PRMD",
        "sensor": "Vicon",
        "movement": "m01_deep_squat",
        "positions_file": Path(positions_path).name,
        "angles_file": Path(angles_path).name,
        "frame_count": len(positions),
        "frame_rate_hz": FRAME_RATE_HZ,
        "duration_seconds": len(positions) / FRAME_RATE_HZ,
        "position_marker_count": len(VICON_POSITION_MARKERS),
        "angle_joint_count": len(VICON_ANGLE_JOINTS),
        "values_per_frame": VALUES_PER_FRAME,
        "position_units": "millimetres",
        "angle_units": "degrees",
        "angle_convention": "Euler YXZ triplets",
        "timestamp_alignment": "provisional row-index alignment; original timestamps unavailable",
        "derived_knee_or_hip_angles": False,
        "assessment_label": "not_assigned",
    }
