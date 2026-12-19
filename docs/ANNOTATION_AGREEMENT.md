# Independent Annotation Agreement Check

## Purpose
Compare two independently produced manual repetition timestamp CSVs before using labels as ground truth. The tool performs one-to-one event matching within a configurable tolerance and lists events that need human review.

## Run
```bash
python scripts/compare_annotations.py --annotator-a data/annotations/squat_001_reviewer_a.csv --annotator-b data/annotations/squat_001_reviewer_b.csv --tolerance-ms 250 --output outputs/squat_001_agreement.json
```

Both CSVs must use the `rep_completion_timestamp_ms` column. The default tolerance is 250 ms and should be selected and documented before reviewing results.

## Report
- Matched events: one-to-one timestamps within tolerance.
- Unmatched events from each reviewer: candidate omissions, extra labels, or ambiguous events.
- Event precision, recall, and F1: symmetric event agreement summaries.
- Mean/median absolute timestamp difference: timing consistency among matched events.
- `review_required`: true whenever either reviewer has unmatched events.

Matching maximizes the number of one-to-one matches, then minimizes total absolute timestamp difference. Each event can be used at most once.

## Adjudication protocol
1. Reviewers annotate independently and should not see the other reviewer's labels or model predictions.
2. Run the agreement check.
3. Inspect every unmatched event and every matched event near the tolerance boundary in the original video.
4. A designated reviewer resolves disagreements using the written annotation definition.
5. Save the adjudicated ground-truth CSV separately; retain both original reviewer files for auditability.

## Important limitations
Agreement is not accuracy: two reviewers can make the same mistake. Timestamp agreement does not measure form quality, pose accuracy, or clinical validity. Choose tolerance based on frame rate and annotation protocol, not to maximize the score after seeing disagreements. If video evidence is ambiguous, flag it rather than guessing.
