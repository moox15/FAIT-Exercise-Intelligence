# Squat Form Annotation Protocol — Draft v0.1

## Status

This is a data-collection protocol draft, not a validated biomechanical standard.
It does not define universal joint-angle cutoffs and must be reviewed by qualified
exercise professionals before collecting production labels. No model prediction may
be used as a label.

## Unit of annotation

One record represents one repetition clip from one pseudonymous session. Each record
must include `participant_id`, a manually assigned participant-level `split`
(`train`, `validation`, or `test`), `rep_start_timestamp_ms`, and
`rep_end_timestamp_ms`. Evidence timestamps must fall inside these rep bounds.
Store the original video in restricted, consent-controlled storage. Never split
repetitions from one participant across different splits. Do not commit participant
videos, faces, names, contact details, or identity keys to this repository.

## Overall labels

- `correct`: the full repetition is assessable and reviewers find no protocol-defined
  fault requiring correction.
- `needs_correction`: the full repetition is assessable and at least one defined
  indicator meets its written correction criterion.
- `cannot_assess`: the relevant evidence is occluded, incomplete, ambiguous, outside
  the supported camera protocol, or otherwise insufficient.

Do not force a binary label when the evidence is unclear. `cannot_assess` is not a
negative class and must be excluded from correct-vs-needs-correction training.

## Candidate indicators — hypotheses only

These candidates require professional review, operational definitions, and evidence
before use. They are not enabled as automated assessments.

1. Knee path relative to foot direction — requires an agreed view and reliable
   landmarks; a single 2D projection is not a diagnosis.
2. Trunk inclination / trunk control — requires a written measurement definition and
   validated camera setup; body proportions and exercise strategy vary.
3. Repetition depth / range of motion — must be defined for the task and context;
   do not use a universal knee angle as a pass/fail threshold.
4. Rep control / observable movement continuity — define the time interval and
   evidence needed; rep-counter phase transitions alone are not form labels.

For each indicator, reviewers must record `present`, `not_observed`, or
`cannot_assess`, a written rationale, and one or more frame/timestamp references.
Do not aggregate indicators into a score in this draft.

## Required review workflow

1. Confirm research consent and clip provenance; assign a pseudonymous session ID.
2. Confirm exercise identity, camera view, clip quality, and repetition boundaries.
3. Two reviewers independently label each rep without seeing each other's labels or
   any model output.
4. A designated adjudicator resolves every disagreement and records a rationale.
5. Preserve both original annotations and the adjudicated record.
6. Run the annotation audit. A metadata pass only establishes process completeness;
   it does not prove correctness or expert validity.
7. Split data by participant, never by frames or repetitions from the same person,
   before model training/evaluation.
8. Report per-class precision/recall, confusion matrix, participant-level results,
   camera-view limits, abstention rate, and false reassurance / false alarm analysis.

## Machine-readable record

See `data/annotations/squat_form_review_template.json`. The helper
`src/dataset/annotation_review.py` checks required provenance, participant split,
rep bounds, evidence timestamps, and adjudication fields. It excludes
`cannot_assess` from binary training eligibility. It does not validate the label's
truth.

After collecting reviewed JSONL records, run:

```bash
python scripts/prepare_squat_form_dataset.py --input data/private_annotations/squat_reviews.jsonl --output outputs/squat_train_index.jsonl --report outputs/squat_train_index_audit.json
```

The script exports only records passing the metadata gate and blocks the entire
export if a participant appears in more than one split. It does not train a model.
Keep the private input and original videos outside the public repository.

## Release gate

No user-facing `correct` / `needs_correction` verdict until:
- qualified reviewers approve the protocol and indicator definitions;
- a sufficiently diverse, consented, adjudicated dataset exists;
- participant-independent evaluation is complete;
- each supported camera view is separately validated;
- an approved validation report and release decision exist;
- the FAIT safety gate remains authoritative.

Until then, the user-facing report must remain `cannot_assess`.
