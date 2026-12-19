import json
import wave
from io import BytesIO

import pytest

from src.feedback.session_feedback import build_feedback_audio, build_session_feedback


def test_builds_trainee_summary_from_rep_events():
    records = [
        {"timestamp_ms": 0, "rep_tracking": {"rep_count": 0, "phase": "setup", "event": "none"}},
        {"timestamp_ms": 1200, "rep_tracking": {"rep_count": 1, "phase": "return_to_top", "event": "rep_completed"}},
        {"timestamp_ms": 1800, "rep_tracking": {"rep_count": 1, "phase": "descent", "event": "invalid_landmarks"}},
    ]
    summaries = [{"duration_seconds": 1.2}, {"duration_seconds": 1.6}]
    result = build_session_feedback("\n".join(json.dumps(item) for item in records), summaries)
    assert result["rep_count"] == 1
    assert result["video_duration_seconds"] == 1.8
    assert result["current_phase_ar"] == "النزول"
    assert result["rep_durations_seconds"] == [1.2, 1.6]
    assert result["average_rep_duration_seconds"] == pytest.approx(1.4)
    assert len(result["completed_rep_events"]) == 1
    assert len(result["tracking_warning_events"]) == 1
    assert result["assessment_status"] == "experimental_rep_tracking_not_form_assessment"


def test_invalid_jsonl_reports_line_number():
    with pytest.raises(ValueError, match="line 2"):
        build_session_feedback('{"timestamp_ms": 0}\nnot-json', [])


def test_audio_track_is_valid_wav():
    feedback = {
        "completed_rep_events": [{"timestamp_ms": 500}],
        "tracking_warning_events": [{"timestamp_ms": 900}],
    }
    audio = build_feedback_audio(feedback)
    with wave.open(BytesIO(audio), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getframerate() == 16000
        assert wav_file.getnframes() > 0


def test_audio_track_handles_no_events():
    audio = build_feedback_audio({
        "completed_rep_events": [],
        "tracking_warning_events": [],
    })
    with wave.open(BytesIO(audio), "rb") as wav_file:
        assert wav_file.getnframes() > 0
