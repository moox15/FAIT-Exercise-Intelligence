"""Dataset export helpers for FAIT pose-analysis sessions.

Raw pose observations are exportable immediately. They are NOT correctness labels.
Only a separately validated assessor may assign correct/incorrect labels.
"""
from __future__ import annotations

import csv
import io
import json
import zipfile
from datetime import datetime, timezone
from typing import Any, Iterable, Mapping


DATASET_SCHEMA = "fait_movement_dataset_v1"


def _jsonl_records(jsonl_text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(jsonl_text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSONL at line {line_number}") from exc
        if not isinstance(item, dict):
            raise ValueError(f"JSONL line {line_number} must contain an object")
        records.append(item)
    if not records:
        raise ValueError("No pose records were supplied")
    return records


def assessment_stub(quality_status: str) -> dict[str, Any]:
    """Return an honest abstention until a validated exercise assessor exists."""
    return {
        "status": "cannot_assess",
        "label": None,
        "reason": (
            "no_validated_exercise_quality_model"
            if quality_status == "data_quality_usable_for_measurements"
            else "session_quality_gate_not_passed"
        ),
        "model_version": None,
        "validation_report_id": None,
        "training_eligible": False,
    }


def _landmark_rows(records: Iterable[Mapping[str, Any]], field: str) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow([
        "frame_index", "timestamp_ms", "landmark_index", "x", "y", "z",
        "visibility", "presence", "coordinate_space",
    ])
    for record in records:
        points = record.get(field) or []
        for point in points:
            if not isinstance(point, Mapping):
                continue
            writer.writerow([
                record.get("frame_index"), record.get("timestamp_ms"),
                point.get("id"), point.get("x"), point.get("y"), point.get("z"),
                point.get("visibility"), point.get("presence"),
                point.get("coordinate_space"),
            ])
    return output.getvalue()


def build_dataset_bundle(
    jsonl_text: str,
    *,
    session_id: str,
    exercise_id: str,
    camera_view: str,
    quality_report: Mapping[str, Any],
) -> bytes:
    """Package raw per-frame observations plus an abstaining assessment.

    No correct/incorrect class is synthesized. A future validated assessor
    must supply a traceable decision and pass the separate training gate.
    """
    if not session_id.strip() or not exercise_id.strip():
        raise ValueError("session_id and exercise_id are required")
    records = _jsonl_records(jsonl_text)
    quality_status = str(
        (quality_report.get("session_validation") or {}).get("status", "unknown")
    )
    assessment = assessment_stub(quality_status)
    metadata = {
        "schema": DATASET_SCHEMA,
        "session_id": session_id,
        "exercise_id": exercise_id,
        "camera_view_user_declared": camera_view,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "frame_count": len(records),
        "pose_detected_frames": sum(bool(r.get("pose_detected", r.get("landmarks"))) for r in records),
        "pose_provider": "mediapipe_pose_landmarker",
        "landmark_schema": "mediapipe_pose_33",
        "quality_status": quality_status,
        "assessment": assessment,
        "privacy": {
            "contains_raw_video": False,
            "participant_id": None,
            "identity_fields_included": False,
            "note": "Use consented, pseudonymous data. Keep raw videos and identity keys in restricted storage.",
        },
        "training_policy": {
            "correct_incorrect_auto_labeling_enabled": False,
            "reason": "No validated exercise-specific assessor is currently enabled.",
            "uncertain_samples_may_be_used_for": ["pose_pipeline_research", "quality_audit"],
            "uncertain_samples_must_not_be_used_for": ["correct_vs_incorrect_supervised_training"],
        },
    }
    annotated_records = []
    for record in records:
        enriched = dict(record)
        enriched["assessment"] = assessment
        enriched["dataset_schema"] = DATASET_SCHEMA
        annotated_records.append(enriched)

    jsonl_out = "\n".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) for r in annotated_records) + "\n"
    image_csv = _landmark_rows(annotated_records, "landmarks")
    world_csv = _landmark_rows(annotated_records, "world_landmarks")

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
        archive.writestr("frames.jsonl", jsonl_out)
        archive.writestr("image_landmarks.csv", image_csv)
        archive.writestr("world_landmarks.csv", world_csv)
        archive.writestr(
            "README.txt",
            "FAIT movement dataset export\n"
            "frames.jsonl contains per-frame pose, kinematics, rep tracking, and assessment state.\n"
            "image_landmarks.csv contains image-normalized landmark observations.\n"
            "world_landmarks.csv contains MediaPipe world-coordinate observations when available.\n"
            "The current assessment is cannot_assess. Do not treat it as correct/incorrect ground truth.\n"
        )
    return buffer.getvalue()
