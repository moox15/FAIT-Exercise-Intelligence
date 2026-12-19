"""Trainee-facing summaries and non-diagnostic audio cues.

Rep events are experimental tracking events, never evidence of correct form.
"""
from __future__ import annotations

import io
import json
import math
import struct
import wave
from typing import Any


PHASE_LABELS_AR = {
    "waiting_for_top": "في انتظار وضع البداية",
    "setup": "وضع البداية",
    "descent": "النزول",
    "bottom_transition": "أدنى نقطة / انتقال",
    "ascent": "الصعود",
    "return_to_top": "العودة لوضع البداية",
}


def build_session_feedback(jsonl_text: str, rep_summaries: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize rep-count events and elapsed source-video time."""
    records = []
    for line_number, line in enumerate(jsonl_text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at line {line_number}") from exc
        if not isinstance(record, dict):
            raise ValueError(f"JSONL line {line_number} must contain an object")
        records.append(record)

    latest_state: dict[str, Any] = {}
    timestamps: list[int] = []
    completed_events: list[dict[str, Any]] = []
    tracking_warnings: list[dict[str, Any]] = []
    for record in records:
        timestamp = record.get("timestamp_ms")
        if isinstance(timestamp, int) and not isinstance(timestamp, bool) and timestamp >= 0:
            timestamps.append(timestamp)
        state = record.get("rep_tracking")
        if not isinstance(state, dict):
            continue
        latest_state = state
        event = state.get("event")
        if event == "rep_completed":
            completed_events.append({
                "rep_number": len(completed_events) + 1,
                "timestamp_ms": timestamp,
            })
        elif event in {
            "invalid_landmarks", "invalid_angle", "angle_out_of_range",
            "invalid_timestamp",
        }:
            tracking_warnings.append({
                "event": event,
                "timestamp_ms": timestamp,
            })

    duration_seconds = (max(timestamps) / 1000.0) if timestamps else 0.0
    durations = [
        float(item["duration_seconds"])
        for item in rep_summaries
        if isinstance(item, dict)
        and isinstance(item.get("duration_seconds"), (int, float))
        and math.isfinite(float(item["duration_seconds"]))
        and float(item["duration_seconds"]) >= 0
    ]
    average = sum(durations) / len(durations) if durations else None
    return {
        "video_duration_seconds": duration_seconds,
        "rep_count": int(latest_state.get("rep_count", len(completed_events)) or 0),
        "current_phase": latest_state.get("phase", "waiting_for_top"),
        "current_phase_ar": PHASE_LABELS_AR.get(
            latest_state.get("phase"), "غير معروف"
        ),
        "completed_rep_events": completed_events,
        "tracking_warning_events": tracking_warnings,
        "rep_durations_seconds": durations,
        "average_rep_duration_seconds": average,
        "assessment_status": "experimental_rep_tracking_not_form_assessment",
    }


def build_feedback_audio(feedback: dict[str, Any], *, sample_rate: int = 16000) -> bytes:
    """Build a short WAV cue track: high beep for counted reps, low double beep for tracking loss."""
    if sample_rate < 8000:
        raise ValueError("sample_rate must be at least 8000 Hz")
    samples: list[int] = []

    def silence(seconds: float) -> None:
        samples.extend([0] * int(sample_rate * seconds))

    def tone(frequency: float, seconds: float, amplitude: float = 0.22) -> None:
        count = int(sample_rate * seconds)
        for index in range(count):
            envelope = min(1.0, index / max(1, int(sample_rate * 0.01)))
            envelope *= min(1.0, (count - index) / max(1, int(sample_rate * 0.02)))
            value = int(32767 * amplitude * envelope * math.sin(
                2.0 * math.pi * frequency * index / sample_rate
            ))
            samples.append(max(-32768, min(32767, value)))

    events = []
    for item in feedback.get("completed_rep_events", []):
        events.append((item.get("timestamp_ms", 0), "rep"))
    for item in feedback.get("tracking_warning_events", []):
        events.append((item.get("timestamp_ms", 0), "tracking"))
    events.sort(key=lambda item: (item[0] if isinstance(item[0], int) else 0, item[1]))

    previous_timestamp = 0
    for timestamp, kind in events:
        timestamp = timestamp if isinstance(timestamp, int) and timestamp >= 0 else previous_timestamp
        gap = max(0.0, min((timestamp - previous_timestamp) / 1000.0, 2.0))
        silence(gap)
        if kind == "rep":
            tone(880.0, 0.16)
        else:
            tone(440.0, 0.10)
            silence(0.06)
            tone(440.0, 0.10)
        silence(0.12)
        previous_timestamp = timestamp

    if not samples:
        silence(0.1)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(struct.pack("<" + "h" * len(samples), *samples))
    return buffer.getvalue()
