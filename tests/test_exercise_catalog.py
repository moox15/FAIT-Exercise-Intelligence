import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "exercises" / "catalog.json"

def test_catalog_has_unique_ids_and_draft_not_claimed_supported():
    data = json.loads(CATALOG.read_text(encoding="utf-8"))
    exercises = data["exercises"]
    ids = [item["exercise_id"] for item in exercises]
    assert len(ids) == len(set(ids))
    for item in exercises:
        assert item["exercise_id"]
        assert item["display_name_en"]
        assert item["display_name_ar"]
        assert item["camera_views"]
        assert item["required_landmarks"]
        assert item["phases"]
        if item["assessment_status"] != "validated":
            assert item["supported_for_form_assessment"] is False
