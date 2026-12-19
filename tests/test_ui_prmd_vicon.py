from pathlib import Path

import pytest

from src.ingestion.ui_prmd_vicon import (
    VICON_ANGLE_JOINTS,
    VICON_POSITION_MARKERS,
    decode_angles,
    decode_positions,
    inspect_pair,
    read_ui_prmd_file,
)


def test_vicon_mapping_has_39_triplets():
    assert len(VICON_POSITION_MARKERS) == 39
    assert len(VICON_ANGLE_JOINTS) == 39


def test_decode_positions_uses_xyz_triplets():
    row = [float(i) for i in range(117)]
    decoded = decode_positions([row])[0]
    assert decoded["markers"]["LFHD"] == {"x_mm": 0.0, "y_mm": 1.0, "z_mm": 2.0}
    assert decoded["markers"]["RKNE"] == {
        "x_mm": 102.0, "y_mm": 103.0, "z_mm": 104.0
    }


def test_decode_angles_uses_yxz_triplets():
    row = [float(i) for i in range(117)]
    decoded = decode_angles([row])[0]
    assert decoded["joints"]["Head"] == {
        "y_deg": 0.0, "x_deg": 1.0, "z_deg": 2.0
    }
    assert decoded["joints"]["LeftKnee"] == {
        "y_deg": 51.0, "x_deg": 52.0, "z_deg": 53.0
    }


def test_reader_rejects_wrong_width(tmp_path: Path):
    source = tmp_path / "bad.txt"
    source.write_text("1,2,3\n", encoding="utf-8")
    with pytest.raises(ValueError, match="expected 117"):
        read_ui_prmd_file(source)


def test_pair_inspection_checks_frame_alignment(tmp_path: Path):
    row = ",".join(str(i) for i in range(117))
    positions = tmp_path / "positions.txt"
    angles = tmp_path / "angles.txt"
    positions.write_text(row + "\n" + row + "\n", encoding="utf-8")
    angles.write_text(row + "\n" + row + "\n", encoding="utf-8")
    summary = inspect_pair(positions, angles)
    assert summary["frame_count"] == 2
    assert summary["angle_convention"] == "Euler YXZ triplets"
    assert summary["assessment_label"] == "not_assigned"
