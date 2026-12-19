# Multi-Session Rep Counter Evaluation — v0.1

## Purpose
Evaluate the experimental squat repetition counter over multiple annotated sessions. This is an offline event-count evaluation, not a movement-quality, injury-risk, or coaching validation.

## Manifest
Start from `data/annotations/dataset_manifest_template.csv`. Each non-empty row describes one session:

- `session_id`: unique session identifier.
- `participant_id`: stable pseudonymous participant identifier (do not put names or personal data here).
- `predictions_path`: JSONL exported by FAIT.
- `ground_truth_path`: CSV with `rep_completion_timestamp_ms`.
- `split`: exactly `train`, `validation`, or `test`.
- Optional descriptive columns: `camera_view`, `fps`, `notes`.

Paths are resolved relative to the manifest file's directory unless absolute. Replace the example row before evaluation. Keep source videos and annotation files access-controlled and document consent and provenance separately; do not commit identifiable videos or personal information to the public repository.

## Run
From the repository root:
```bash
python scripts/evaluate_rep_counter_dataset.py --manifest data/annotations/dataset_manifest.csv --tolerance-ms 750 --output outputs/dataset_metrics.json
```

The script reports:
- **Micro aggregate:** pooled TP/FP/FN, precision, recall, F1, count error, timing error, and valid-frame ratio.
- **Macro session average:** average session-level precision, recall, F1, absolute count error, and valid-frame ratio.
- **Per-session metrics:** results and basic metadata for every session.

Micro and macro values answer different questions. Micro scores weight sessions by event/frame volume; macro scores give each session equal weight.

## Leakage checks and split discipline
The evaluator rejects duplicate session IDs, missing required fields/files, invalid split names, and any participant appearing in more than one split. Use participant-independent splits: a participant must belong to only one of train, validation, or test. Do not tune thresholds against the final test participants.

A manifest split is a bookkeeping and leakage guard, not proof that the model was trained correctly or that the dataset is representative. For a pure rule-based counter, use validation participants for threshold development and reserve test participants for one final evaluation.

## Annotation and dataset quality
Use the same timestamp convention for predictions and labels: milliseconds from the start of the source video. Annotate only complete repetitions using the agreed top/start-position definition. Resolve annotator disagreements before evaluation. Record camera view, frame rate, occlusion, lighting, clothing, and relevant capture conditions. Document dataset source, license/permission, consent, annotator, and protocol in an access-controlled data record.

## Limitations
A high repetition-event F1 does not establish correct joint angles, safe technique, exercise suitability, clinical validity, or correctness of feedback. Continue to abstain when pose evidence is insufficient. This evaluator does not replace expert review or the FAIT safety gate.
