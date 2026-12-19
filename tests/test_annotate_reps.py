import csv

import pytest

from scripts.annotate_reps import (
    CSV_COLUMN,
    frame_timestamp_ms,
    load_annotations,
    normalize_timestamps,
    save_annotations,
)


def test_frame_timestamp_uses_video_timeline():
    assert frame_timestamp_ms(30, 30.0) == 1000
    assert frame_timestamp_ms(15, 30.0) == 500


@pytest.mark.parametrize("frame_index,fps", [(-1, 30), (0, 0), (0, -1)])
def test_frame_timestamp_rejects_invalid_input(frame_index, fps):
    with pytest.raises(ValueError):
        frame_timestamp_ms(frame_index, fps)


def test_normalize_sorts_and_deduplicates():
    assert normalize_timestamps([900, 100, 900, 500]) == [100, 500, 900]


def test_normalize_rejects_negative_timestamp():
    with pytest.raises(ValueError):
        normalize_timestamps([100, -1])


def test_save_and_load_round_trip(tmp_path):
    path = tmp_path / "labels.csv"
    save_annotations(path, [1200, 300, 1200])
    assert load_annotations(path) == [300, 1200]
    with path.open(newline="", encoding="utf-8") as handle:
        assert next(csv.DictReader(handle))[CSV_COLUMN] == "300"


def test_load_missing_file_returns_empty(tmp_path):
    assert load_annotations(tmp_path / "missing.csv") == []


def test_load_rejects_invalid_timestamp(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(f"{CSV_COLUMN}\nnot-a-number\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid integer"):
        load_annotations(path)


def test_save_creates_parent_directory(tmp_path):
    path = tmp_path / "nested" / "labels.csv"
    save_annotations(path, [42])
    assert path.is_file()
    assert load_annotations(path) == [42]
