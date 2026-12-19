# Phase Detection Evaluation

## Purpose
Evaluate the experimental state-machine phase stream against independently reviewed phase intervals. The evaluator does not alter the app, state machine, thresholds, or safety gate.

## Prepare a phase mapping
The state-machine labels are `waiting_for_top`, `ready`, `descending`, `bottom`, and `ascending`. Manual annotation labels are `setup`, `descent`, `bottom_transition`, `ascent`, and `return_to_top`.

These vocabularies are not equivalent. In particular, `ready` can occur at more than one point in a repetition, and a single state snapshot cannot distinguish setup from return-to-top. Therefore, create and review a mapping JSON explicitly for the evaluation protocol. Do not map ambiguous states merely to make every class score.

Example conservative mapping file (only direct movement correspondences):
```json
{
  "descending": "descent",
  "bottom": "bottom_transition",
  "ascending": "ascent"
}
```

Unmapped valid model states are retained as `unmapped:<state>` predictions in frame-level confusion results. They are not silently discarded or assigned to a manual class.

## Run
```bash
python scripts/evaluate_phase_detection.py --predictions outputs/session_landmarks.jsonl --ground-truth data/annotations/session_001_phases.csv --phase-map data/annotations/phase_map.json --max-gap-ms 250 --iou-threshold 0.5 --output outputs/session_phase_metrics.json
```

## Metrics
- Frame-level confusion matrix: rows are manual ground-truth labels; columns are mapped predictions.
- Per-class precision, recall, and F1 from samples whose prediction timestamps fall inside reviewed ground-truth intervals.
- Frame-level accuracy and count of unavailable prediction frames.
- Interval-level one-to-one matching for same-class segments using temporal Intersection over Union (IoU).
- Mean IoU and absolute start/end boundary timing errors for matched intervals.

Prediction intervals are reconstructed from consecutive valid frame-level phase snapshots. The last sample endpoint is approximated as timestamp + 1 ms. A segment needs at least two samples. Use consistent frame sampling and inspect this approximation before interpreting boundary errors.

## Interpretation and limitations
- Metrics are conditional on the explicit state-to-label mapping.
- Frame-level scoring uses only prediction timestamps inside annotated intervals; it is not a continuous-time score over every millisecond.
- Intervals absent from manual annotations are not treated as background; gaps are excluded from frame-level scoring.
- Interval-level matching is greedy by descending IoU and is an engineering diagnostic, not a statistical confidence interval.
- The current state machine's `ready` state does not distinguish setup from return-to-top; this requires a richer state model or explicit event-based boundary logic before those classes can be evaluated fairly.
- Annotation quality, reviewer agreement, camera conditions, and participant-level held-out splits must be checked before claiming generalization.
- This tool does not evaluate form quality, injury risk, clinical safety, or coaching quality. Do not use its output to generate automatic feedback or bypass the FAIT safety gate.
