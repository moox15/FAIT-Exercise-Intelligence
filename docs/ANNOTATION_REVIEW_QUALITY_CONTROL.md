# Annotation Review Quality-Control Tool

## Purpose

`scripts/audit_annotation_reviews.py` checks one session's per-repetition review
summary CSV. Each row records two independent reviewers and the adjudication state.
It checks required fields, distinct reviewer IDs, controlled vocabulary, duplicate
rep indexes, uncertainty notes, and whether disagreements have been adjudicated.

## Template

Start with `data/annotations/squat_review_template.csv`. Use one row per rep index
within a session. Keep the original reviewer timestamp CSVs separately; this review
summary does not replace them.

## Run

```bash
python scripts/audit_annotation_reviews.py --review-csv data/annotations/session_001_review.csv --output outputs/session_001_review_qc.json
```

Exit code 1 indicates structural errors. `review_required` indicates unresolved
adjudication or documented uncertainty. `review_workflow_complete` means the
review record passed these metadata checks only.

## Required review rules

- Reviewer A and reviewer B must be distinct people and use pseudonymous IDs.
- They annotate independently before seeing each other's labels or model output.
- Record the exact protocol version used.
- Any disagreement across clip quality, assessability, rep completeness, or phase
  annotation status requires adjudication and a written adjudication note.
- Limited, partial, unclear, or unassessable cases require an uncertainty reason.
- Keep original reviewer annotations and the adjudicated output as separate files.

## Critical limitation

The tool never approves ground truth and never labels a movement correct, incorrect,
safe, or unsafe. A complete workflow record is not evidence of annotation accuracy.
A designated data owner must separately review provenance, consent, clip usability,
and dataset inclusion. The FAIT safety gate remains separate and authoritative.