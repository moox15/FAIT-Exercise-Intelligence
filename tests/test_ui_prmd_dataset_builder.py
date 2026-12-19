from pathlib import Path

import pytest

from scripts.build_ui_prmd_vicon_dataset import (
    aggregate_recording,
    build_dataset,
    infer_label,
    infer_participant,
)


def test_infer_source_labels_and_participant():
    good = Path("data/segmented_movements/Vicon/m01_s03_e02_positions.txt")
    bad = Path("data/incorrect_segmented_movements/Vicon/m01_s03_e02_positions.txt")
    assert infer_label(good) == 0
    assert infer_label(bad) == 1
    assert infer_participant(good) == "subject_03"


def test_infer_participant_fails_closed():
    with pytest.raises(ValueError, match="Cannot infer participant"):
        infer_participant(Path("Vicon/deep_squat_positions.txt"))


def test_aggregate_recording_is_one_vector_with_summary_statistics():
    rows = [
        {"frame_index": 0, "timestamp_ms_nominal": 0, "feature_a": 1.0, "feature_b": 2.0},
        {"frame_index": 1, "timestamp_ms_nominal": 10, "feature_a": 3.0, "feature_b": 4.0},
    ]
    result = aggregate_recording(rows)
    assert result["feature_a__mean"] == 2.0
    assert result["feature_a__range"] == 2.0
    assert result["recording_frame_count"] == 2.0


def test_build_dataset_requires_paired_vicon_files(tmp_path: Path):
    root = tmp_path / "dataset"
    folder = root / "segmented_movements" / "Vicon"
    folder.mkdir(parents=True)
    row = ",".join(str(float(i)) for i in range(117))
    (folder / "m01_s01_e02_positions.txt").write_text(row + "\n", encoding="utf-8")
    (folder / "m01_s01_e02_angles.txt").write_text(row + "\n", encoding="utf-8")
    summary = build_dataset(root, tmp_path / "out")
    assert summary["records_written"] == 1
    assert summary["class_counts"]["source_segmented"] == 1
    assert summary["participant_count"] == 1



def test_infer_label_accepts_archive_folder_spaces():
    assert infer_label(Path("UI-PRMD/Incorrect Segmented Movements/Vicon/m01_s02_e01_positions.txt")) == 1
    assert infer_label(Path("UI-PRMD/Segmented Movements/Vicon/m01_s02_e01_positions.txt")) == 0
