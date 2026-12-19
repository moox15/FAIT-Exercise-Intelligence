# Squat Biomechanical Feature Engine v0.1

## Purpose and boundary

This module converts existing valid squat joint-angle records into time-series
measurements and explicitly delimited repetition summaries. It does not classify
form, judge safety, diagnose, recommend exercise changes, or generate coaching
feedback. It does not bypass or replace the FAIT safety gate.

Inputs are the existing `extract_squat_kinematics()` output, timestamps in
milliseconds, and phase/event labels already emitted by the v0.2 state machine.
The coordinate source remains MediaPipe world landmarks; these are model-derived
coordinates, not calibrated motion-capture ground truth.

## Frame-level measurements

`extract_squat_biomechanical_features()` returns:

- Four valid joint angles: left/right knee and left/right hip, in degrees.
- Knee and hip bilateral absolute angle differences, only when both sides are valid.
- Per-joint finite-difference angular velocity in degrees/second.
- Explicit invalid reasons when current/previous angles are missing or the time
  delta is not strictly positive and no greater than the configured maximum.

No interpolation is performed. The first sample has no velocity. A missing
sample does not create a synthetic value. Callers should pass the previous
feature record, not an arbitrary older sample.

## Repetition-level aggregation

`SquatRepFeatureAccumulator` is deliberately explicit: call `start()` on a
trusted rep-start event, `update()` for each sampled frame, and `finish()`
only on a trusted completion event. It does not infer rep boundaries itself.

It reports:
- Rep duration in milliseconds and seconds (tempo proxy).
- Observed phase durations from supplied phase transitions.
- Per-joint range of motion (maximum minus minimum valid observed angle).
- Mean and maximum absolute bilateral angle differences.
- Valid sample counts and abstention when fewer than the configured minimum
  valid samples exist.

The caller must not treat a state-machine event as validated ground truth.
Aborted/incomplete repetitions should not be finalized as completed reps.
Phase durations are sampling-boundary approximations, not continuous-time
measurements.

## Important interpretation limits

- Range of motion is a descriptive range in the observed samples, not a
  recommended or medically appropriate target.
- Left/right angle differences are geometric asymmetry descriptors, not proof
  of dysfunction or injury risk.
- Angular velocity is a finite-difference estimate and is sensitive to pose
  noise, frame rate, occlusion, coordinate conventions, and timestamp quality.
- Rep duration is a simple tempo proxy; it is not a validated tempo-quality score.
- MediaPipe world landmarks are not individualized anatomical calibration.
- Camera placement, occlusion, body proportions, and model error can affect all
  measurements.
- The engine does not compute joint torque, force, loading, muscle activation,
  or clinical biomechanics.

## Validation required before product claims

1. Test deterministic mathematical behavior and invalid-data abstention.
2. Collect consented, de-identified sessions across camera views and participant
   variation; keep raw videos outside this public repository.
3. Establish independent annotation protocols and adjudicate disagreements.
4. Compare angles and temporal features against an appropriate reference system
   before making accuracy claims.
5. Report per-participant and per-condition errors, not only pooled averages.
6. Obtain qualified domain review before any coaching or safety interpretation.

## Streamlit integration and JSONL schema v0.4

The video workflow now appends `biomechanical_features` to each JSONL frame
record and shows summaries for repetitions that the experimental state machine
marks complete. Rep aggregation starts on `descent_started` and finalizes on
`rep_completed`; these are provisional algorithmic boundaries, not manually
verified ground truth. Incomplete/aborted attempts are not presented as completed
rep summaries.

Frame timestamps are derived from frame index and the container-reported
constant FPS, rather than analysis wall-clock time, so angular velocity reflects
the video timeline rather than machine processing speed. This assumes constant
frame rate. Variable-frame-rate video must be normalized or supplied with
reliable per-frame presentation timestamps before velocity/tempo results are
interpreted.

A start and completion boundary may coincide with a sampled frame timestamp.
The accumulator accepts that boundary while still requiring strictly increasing
timestamps between distinct samples.

This integration adds measurement display and export only. It does not change
the Streamlit coaching feedback (none is enabled), rep counter thresholds,
exercise catalog approval status, or safety logic.
