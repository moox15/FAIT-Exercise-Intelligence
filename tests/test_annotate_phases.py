import csv

import pytest

from scripts.annotate_phases import COLUMNS, load_segments, save_segments, validate_segments


def segment(rep, phase, start, end):
    return {
        "rep_index": rep, "phase": phase, "start_ms": start, "end_ms": end,
        "annotator_id": "reviewer_pseudo_01",
        "protocol_version": "phase-v1", "notes": "",
    }


def test_valid_segments_are_sorted_by_rep_and_time():
    result = validate_segments([
        segment(2, "ascent", 300, 500),
        segment(1, "descent", 100, 200),
    ])
    assert [(item["rep_index"], item["phase"]) for item in result] == [
        (1, "descent"), (2, "ascent")
    ]


@pytest.mark.parametrize("bad", [
    segment(0, "setup", 0, 100),
    segment(1, "unknown", 0, 100),
    segment(1, "setup", -1, 100),
    segment(1, "setup", 100, 100),
    segment(1, "setup", 200, 100),
])
def test_invalid_segment_is_rejected(bad):
    with pytest.raises(ValueError):
        validate_segments([bad])


def test_overlapping_intervals_are_rejected_even_across_reps():
    with pytest.raises(ValueError, match="Overlapping"):
        validate_segments([
            segment(1, "descent", 100, 300),
            segment(2, "setup", 250, 400),
        ])


def test_touching_intervals_are_allowed():
    result = validate_segments([
        segment(1, "descent", 100, 200),
        segment(1, "bottom_transition", 200, 250),
    ])
    assert len(result) == 2


def test_save_load_round_trip(tmp_path):
    path = tmp_path / "nested" / "phases.csv"
    save_segments(path, [segment(1, "descent", 100, 200)])
    loaded = load_segments(path)
    assert loaded[0]["phase"] == "descent"
    assert loaded[0]["start_ms"] == 100


def test_empty_missing_file_returns_empty(tmp_path):
    assert load_segments(tmp_path / "not-created.csv") == []


def test_csv_header_is_validated(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("phase,start_ms\ndescent,100\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must contain columns"):
        load_segments(path)


def test_saved_csv_contains_expected_columns(tmp_path):
    path = tmp_path / "phases.csv"
    save_segments(path, [segment(1, "setup", 0, 120)])
    with path.open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == COLUMNS
