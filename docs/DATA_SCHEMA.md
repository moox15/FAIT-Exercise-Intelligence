# Movement Data Schema

## 1. Design goals
- Preserve raw observations separately from derived features.
- Support multiple pose providers and skeleton topologies.
- Include timestamps, coordinate spaces, confidence, and provenance.
- Make missing or invalid values explicit.
- Support frame-level and sequence-level annotations.
- Keep participant identity pseudonymous.

## 2. Core entities

### Session
```json
{
  "session_id": "session_001",
  "participant_id": "participant_pseudo_001",
  "started_at": "2026-01-01T10:00:00Z",
  "capture_device": "camera_unknown",
  "camera_view": "left_side",
  "pose_provider": "mediapipe_pose_landmarker",
  "pose_model_version": "record_exact_version",
  "consent_record_id": "consent_ref_001"
}
```

### Frame pose
```json
{
  "session_id": "session_001",
  "frame_index": 42,
  "timestamp_ms": 1400,
  "coordinate_space": "mediapipe_normalized",
  "landmark_schema": "mediapipe_pose_33",
  "landmarks": [
    {
      "id": 25,
      "name": "left_knee",
      "x": 0.51,
      "y": 0.63,
      "z": -0.04,
      "visibility": 0.98,
      "presence": 0.99
    }
  ]
}
```

### Derived feature
```json
{
  "session_id": "session_001",
  "frame_index": 42,
  "feature_id": "left_knee_angle",
  "value": 92.4,
  "unit": "degree",
  "coordinate_space": "mediapipe_world",
  "valid": true,
  "confidence": 0.96,
  "algorithm_version": "angle-v0.1"
}
```

### Sequence annotation
```json
{
  "session_id": "session_001",
  "exercise_id": "bodyweight_squat",
  "start_ms": 500,
  "end_ms": 4200,
  "movement_phases": [
    {"start_ms": 500, "end_ms": 900, "phase": "setup"},
    {"start_ms": 900, "end_ms": 1900, "phase": "eccentric"},
    {"start_ms": 1900, "end_ms": 2300, "phase": "bottom_transition"},
    {"start_ms": 2300, "end_ms": 3700, "phase": "concentric"}
  ],
  "rep_count": 1,
  "annotation_source": "reviewer",
  "annotation_protocol_version": "v0.1"
}
```

All example values are synthetic placeholders, not real participant data.


### Manual movement-phase interval annotation

The phase annotator writes one CSV row per reviewed interval:

```csv
rep_index,phase,start_ms,end_ms,annotator_id,protocol_version,notes
1,descent,900,1500,reviewer_pseudo_01,phase-v1,
1,bottom_transition,1500,1700,reviewer_pseudo_01,phase-v1,
```

Allowed initial phase labels: `setup`, `descent`, `bottom_transition`, `ascent`, and `return_to_top`. Start timestamps are inclusive and end timestamps are exclusive boundaries. Intervals may touch but must not overlap. Missing phases and gaps are allowed and must be reviewed; they are not automatically inferred. Use pseudonymous annotator IDs. These are manual labels and must remain separate from model predictions.

## 3. Required metadata
Every dataset ingestion must include source, version, license, source skeleton format, coordinate system, units, participant split, preprocessing version, and annotation provenance.

## 4. Storage recommendations
- JSONL or Parquet for structured frame/feature records.
- CSV for small, human-readable exports.
- Video files stored separately with restricted access and retention controls.
- Never store secrets, access tokens, or personally identifying participant information in the repository.

## 5. Validation
Schemas should be versioned and validated in tests. Reject malformed timestamps, unknown landmark IDs, invalid units, impossible confidence ranges, and unlabelled coordinate spaces.
