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


## 6. Squat biomechanical feature records (v0.1)

The frame-level feature engine may emit the following derived record shape:

```json
{
  "feature_set": "squat_biomechanical_features_v0.1",
  "timestamp_ms": 1200,
  "joint_angles_degrees": {
    "left_knee": 98.2,
    "right_knee": 101.4,
    "left_hip": 112.0,
    "right_hip": 110.7
  },
  "bilateral_asymmetry": {
    "knee": {"absolute_difference_degrees": 3.2, "valid": true},
    "hip": {"absolute_difference_degrees": 1.3, "valid": true}
  },
  "angular_velocity": {
    "left_knee": {"value_degrees_per_second": -42.0, "valid": true, "reason": null}
  },
  "assessment_status": "measurement_only_not_form_assessment"
}
```

The example is synthetic. Missing/invalid measurements are represented as null
with an explicit validity flag and reason. Angular velocity requires two valid
samples with strictly increasing timestamps no farther apart than the configured
maximum gap. Values are descriptive measurements, not form-quality labels.

Repetition summaries are produced only when the caller explicitly supplies
rep-start and rep-completion boundaries. They include duration, observed phase
durations, per-joint observed range of motion, and bilateral angle-difference
summaries. Do not infer a completed repetition from an incomplete or aborted
cycle. See [the feature engine protocol](BIOMECHANICAL_FEATURES.md).


## 7. Video analysis JSONL schema v0.4

The Streamlit analysis export uses schema version `0.4`. When a pose is
detected, each frame may include `kinematics`, `biomechanical_features`, and
`rep_tracking`. When no pose is detected, `pose_detected` is false and the
biomechanical feature values are explicitly invalid rather than interpolated.
The timestamp is derived from frame index and reported constant FPS; it is not
a reliable presentation timestamp for variable-frame-rate media.

Rep summaries are currently generated in the UI session when the experimental
state machine emits `rep_completed`. The summary is a derived view, not
ground-truth annotation. Use manual annotations and independent review for
evaluation.


## 8. Movement-quality eligibility decision

The validation gate emits an eligibility record, not a form score:

```json
{
  "schema_version": "movement_quality_eligibility_v0.1",
  "exercise_assessment": "not_assessed",
  "indicator_results": [
    {
      "indicator_id": "squat_candidate_observation",
      "decision": "cannot_assess",
      "blockers": ["indicator_not_validated"],
      "assessment_status": "eligibility_only_not_form_assessment",
      "automated_feedback_permitted": false
    }
  ],
  "aggregate_score": null,
  "automated_feedback_permitted": false,
  "safety_decision": "allow",
  "policy": "evidence_before_feedback"
}
```

The example is synthetic. A successful eligibility decision means only
`eligible_for_human_review`; it is not a correctness judgment and does not
authorize automated feedback. Safety caution/block decisions remain
authoritative.
