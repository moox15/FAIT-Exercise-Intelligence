# Pose Dataset Ingestion and Canonicalization v0.1

## Purpose

`src/ingestion/pose_records.py` validates frame-level pose records and writes a
provider-labelled canonical JSONL representation. It preserves coordinate
values exactly; it does not infer skeleton mappings, convert units, resample
timestamps, interpolate missing landmarks, or combine coordinate spaces.

## Canonical frame record

Each output record contains:
- `schema`: `fait_pose_frame_v1`.
- `session_id`, `frame_index`, and `timestamp_ms`.
- `pose_detected` and a list of named landmarks.
- Explicit `provider`, `model_version`, `coordinate_space`, `units`, and
  `landmark_schema` metadata.
- Per-landmark finite x/y/z values, optional visibility/presence in [0, 1],
  and the same declared coordinate-space label.
- Provenance showing ingestion version and that coordinate values were not transformed.

Frames with no detected pose are valid only when `pose_detected=false` and
`landmarks=[]`. A detected pose with no landmarks is rejected.

## Run

```bash
python scripts/ingest_pose_jsonl.py --input outputs/session.jsonl --output outputs/session.canonical.jsonl --session-id session_pseudo_001 --provider mediapipe_pose_landmarker --model-version exact-model-version --coordinate-space mediapipe_world --units meter --landmark-schema mediapipe_pose_33
```

Supply metadata from the actual producer/export configuration. The example
arguments are placeholders, not values to copy blindly. Use `normalized` for
normalized image coordinates only when that is what the source actually emits.
Do not label pixel coordinates as meters or world coordinates.

## Validation rules

- Frame indices and timestamps are non-negative integers and strictly increase
  within one JSONL session.
- Landmark names are present and unique; optional IDs are unique non-negative integers.
- x/y/z values are finite; visibility/presence, when present, are finite and in [0, 1].
- Missing pose observations stay explicitly missing; no interpolation is performed.
- The converter rejects malformed JSON, invalid values, or empty input.

## Limitations

Canonicalization is structural normalization, not biomechanical calibration or
cross-provider equivalence. Landmark names and topology must be mapped and
validated separately for each provider. Units and coordinate spaces are
declared by the caller and are not independently verified by this tool.
This pipeline does not assess movement quality, injury risk, or safety. The
FAIT safety gate remains independent and authoritative.