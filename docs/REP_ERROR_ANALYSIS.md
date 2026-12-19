# Squat Repetition Error Analysis

## Purpose
`scripts/analyze_rep_errors.py` diagnoses repetition-event matching errors and adds the nearest available state-machine phase as context. It does not change the live rep counter, its thresholds, or app feedback.

## Command
```bash
python scripts/analyze_rep_errors.py --predictions outputs/session_landmarks.jsonl --ground-truth data/annotations/session_ground_truth.csv --tolerance-ms 750 --context-window-ms 1000 --output outputs/session_error_analysis.json
```

The ground-truth CSV must contain `rep_completion_timestamp_ms`. The prediction JSONL is the schema exported by the app and contains `timestamp_ms` plus `rep_tracking.phase` and `rep_tracking.event`.

## Matching and diagnostics
- Uses one-to-one timestamp matching within the configured tolerance.
- Reports true positives, false positives, and false negatives.
- For matched events, reports signed timing error and whether the predicted event was early, late, or exact.
- Adds nearest-frame phase context for each event; false negatives use the nearest prediction frame to the ground-truth timestamp.
- Groups event classifications by the phase snapshot attached to that nearest frame.
- Phase context is omitted when the nearest frame is outside the configured context window.

## Important interpretation limits
The current manual annotation format labels completed-repetition timestamps only. It does not label descent, bottom, ascent, or return-to-top intervals. Therefore:
1. Phase attribution is prediction-side context, not ground-truth phase attribution.
2. The state-machine phase at a `rep_completed` timestamp is a post-transition snapshot and may be `ready`; it must not be interpreted as proof that the rep was completed during the `ready` phase.
3. A false negative's nearest phase is contextual only; it does not identify the true phase in which the model failed.
4. Phase-group counts are diagnostic clues for human review, not validated phase-specific error rates.

For genuine phase-specific evaluation, add an independently reviewed phase-interval annotation protocol and compare predicted phases against those labels. Keep participant-level splits intact and adjudicate ambiguous annotations.

This tool evaluates repetition events only. It does not assess movement form, injury risk, clinical safety, or coaching quality. No automatic feedback or safety decision should be based on this report.
