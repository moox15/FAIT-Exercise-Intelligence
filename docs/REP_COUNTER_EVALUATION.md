# Rep Counter Evaluation Protocol — v0.1

## Purpose
Compare automatically detected rep-completion events from a FAIT JSONL session with manually annotated rep-completion timestamps. This measures repetition counting, not exercise form quality.

## Ground-truth annotation
Create one CSV per video with a header named `rep_completion_timestamp_ms`. Add one timestamp (milliseconds on the same video timeline) for each manually confirmed complete repetition. Annotate the instant the participant returns to the defined top/start position. Do not include partial repetitions.

Template: `data/annotations/squat_ground_truth_template.csv`.

## Run evaluation
After exporting the session JSONL from the Streamlit app:
```bash
python scripts/evaluate_rep_counter.py --predictions outputs/session_landmarks.jsonl --ground-truth data/annotations/session_ground_truth.csv --tolerance-ms 750 --output outputs/session_metrics.json
```

## Metrics
- True positives / false positives / false negatives: one-to-one event matches within the configured time tolerance.
- Precision, recall, and F1: event detection quality.
- Count error and absolute count error: total repetitions compared with manual ground truth.
- Mean/median absolute event timing error: timing offset for matched events.
- Tracking-valid frame ratio: share of frames where the state machine received valid observations.

## Matching policy
Each ground-truth event can match at most one predicted event. Each predicted event can match at most one ground-truth event. Matching is chronological and requires absolute timestamp difference <= tolerance. Default tolerance is 750 ms and must be reported with results.

## Evaluation discipline
- Keep a participant/session-level split; do not tune thresholds on the final held-out evaluation set.
- Annotate videos independently and resolve disagreements before scoring.
- Report per-video and aggregate results; do not rely on one clip.
- Include camera view, frame rate, occlusion, clothing, lighting, and participant diversity in the dataset log.
- A high rep-count F1 does not validate joint-angle accuracy, movement quality, injury risk, or coaching advice.
- This evaluator does not replace expert review or the FAIT safety gate.
