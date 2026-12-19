"""Canonical, evidence-preserving ingestion for frame-level pose records."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Iterable, Mapping

CANONICAL_SCHEMA = "fait_pose_frame_v1"
REQUIRED_METADATA = ("session_id", "provider", "model_version", "coordinate_space", "units", "landmark_schema")


def _non_negative_integer(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ValueError(f"{field} must be a non-negative integer")
    try:
        number = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a non-negative integer") from exc
    if str(value).strip() not in {str(number), f"{number}.0"} or number < 0:
        raise ValueError(f"{field} must be a non-negative integer")
    return number


def _finite_number(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric") from exc
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    return number


def _normalize_landmarks(raw: Any, coordinate_space: str) -> list[dict[str, Any]]:
    if raw is None:
        return []
    entries: list[tuple[str | None, Any]] = []
    if isinstance(raw, Mapping):
        entries = [(str(name), value) for name, value in raw.items()]
    elif isinstance(raw, list):
        entries = [(None, value) for value in raw]
    else:
        raise ValueError("landmarks must be a list, object, or null")

    normalized: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    seen_ids: set[int] = set()
    for index, (map_name, item) in enumerate(entries):
        if not isinstance(item, Mapping):
            raise ValueError(f"landmark[{index}] must be an object")
        name_value = item.get("name", map_name)
        if name_value is None or not str(name_value).strip():
            raise ValueError(f"landmark[{index}] is missing a stable name")
        name = str(name_value).strip()
        if name in seen_names:
            raise ValueError(f"duplicate landmark name: {name}")
        seen_names.add(name)
        point = {"name": name}
        if item.get("id") is not None:
            try:
                landmark_id = int(item["id"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"landmark {name}: id must be an integer") from exc
            if landmark_id < 0 or landmark_id in seen_ids:
                raise ValueError(f"landmark {name}: id must be unique and non-negative")
            seen_ids.add(landmark_id)
            point["id"] = landmark_id
        if item.get("source_index") is not None:
            point["source_index"] = _non_negative_integer(item["source_index"], f"landmark {name}.source_index")
        for axis in ("x", "y", "z"):
            if axis not in item:
                raise ValueError(f"landmark {name}: missing {axis} coordinate")
            point[axis] = _finite_number(item[axis], f"landmark {name}.{axis}")
        for confidence_key in ("visibility", "presence"):
            if item.get(confidence_key) is not None:
                confidence = _finite_number(item[confidence_key], f"landmark {name}.{confidence_key}")
                if not 0.0 <= confidence <= 1.0:
                    raise ValueError(f"landmark {name}.{confidence_key} must be in [0, 1]")
                point[confidence_key] = confidence
        point["coordinate_space"] = coordinate_space
        normalized.append(point)
    return normalized


def normalize_pose_record(record: Mapping[str, Any], metadata: Mapping[str, str]) -> dict[str, Any]:
    """Validate and normalize one frame without changing coordinate values."""
    if not isinstance(record, Mapping):
        raise ValueError("each input record must be a JSON object")
    missing = [key for key in REQUIRED_METADATA if not str(metadata.get(key, "")).strip()]
    if missing:
        raise ValueError("missing explicit ingestion metadata: " + ", ".join(missing))
    session_id = str(metadata["session_id"]).strip()
    coordinate_space = str(metadata["coordinate_space"]).strip()
    try:
        frame_index = _non_negative_integer(record["frame_index"], "frame_index")
        timestamp_ms = _non_negative_integer(record["timestamp_ms"], "timestamp_ms")
    except KeyError as exc:
        raise ValueError("frame_index and timestamp_ms are required") from exc
    pose_detected = record.get("pose_detected", True)
    if not isinstance(pose_detected, bool):
        raise ValueError("pose_detected must be boolean")
    raw_landmarks = record.get("landmarks", [])
    landmarks = _normalize_landmarks(raw_landmarks, coordinate_space)
    if pose_detected and not landmarks:
        raise ValueError("pose_detected is true but no landmarks were supplied")
    if not pose_detected and landmarks:
        raise ValueError("pose_detected is false but landmarks were supplied")
    return {
        "schema": CANONICAL_SCHEMA,
        "session_id": session_id,
        "frame_index": frame_index,
        "timestamp_ms": timestamp_ms,
        "pose_detected": pose_detected,
        "provider": str(metadata["provider"]).strip(),
        "model_version": str(metadata["model_version"]).strip(),
        "coordinate_space": coordinate_space,
        "units": str(metadata["units"]).strip(),
        "landmark_schema": str(metadata["landmark_schema"]).strip(),
        "landmarks": landmarks,
        "provenance": {
            "ingestion_version": "0.1",
            "source_schema": str(record.get("schema_version", record.get("schema", "unspecified"))),
            "coordinate_values_transformed": False,
        },
    }


def normalize_jsonl(input_path: Path, output_path: Path, metadata: Mapping[str, str]) -> dict[str, Any]:
    """Normalize a JSONL stream and enforce one session with strictly increasing frames/time."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    previous_frame = -1
    previous_timestamp = -1
    temporary = output_path.with_name(output_path.name + ".tmp")
    try:
        with input_path.open("r", encoding="utf-8") as source, temporary.open("w", encoding="utf-8", newline="\n") as target:
            for line_number, line in enumerate(source, 1):
                if not line.strip():
                    continue
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"input line {line_number}: invalid JSON: {exc}") from exc
                normalized = normalize_pose_record(raw, metadata)
                if normalized["frame_index"] <= previous_frame:
                    raise ValueError(f"input line {line_number}: frame_index must strictly increase")
                if normalized["timestamp_ms"] <= previous_timestamp:
                    raise ValueError(f"input line {line_number}: timestamp_ms must strictly increase")
                previous_frame = normalized["frame_index"]
                previous_timestamp = normalized["timestamp_ms"]
                target.write(json.dumps(normalized, ensure_ascii=False, allow_nan=False) + "\n")
                count += 1
        if count == 0:
            raise ValueError("input JSONL contains no frame records")
        temporary.replace(output_path)
    except Exception:
        if temporary.exists():
            temporary.unlink()
        raise
    return {
        "ingestion_version": "0.1", "schema": CANONICAL_SCHEMA,
        "session_id": metadata["session_id"], "record_count": count,
        "last_frame_index": previous_frame, "last_timestamp_ms": previous_timestamp,
        "output": str(output_path), "coordinate_values_transformed": False,
    }