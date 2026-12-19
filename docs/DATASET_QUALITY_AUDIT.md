# Dataset Quality and Coverage Audit

## Purpose
Audit the dataset manifest for missing capture metadata, invalid FPS, duplicate session identifiers, participant leakage across splits, and sparse test-participant coverage. This is a metadata audit; it does not watch videos or certify dataset quality.

## Manifest fields
The manifest keeps the evaluator's required fields:
- `session_id`, `participant_id`, `predictions_path`, `ground_truth_path`, `split`.

Recommended capture and governance metadata:
- `video_path`: private path or controlled reference to source video.
- `camera_view`: e.g. front, side, oblique.
- `fps`: reported source frame rate.
- `occlusion_level`: reviewer-described none, low, medium, high, or unknown.
- `lighting`: reviewer-described capture condition.
- `clothing`: broad description relevant to landmark visibility.
- `consent_status`, `source`, `license_status`: governance metadata; values are not independently verified.
- `annotation_status`: e.g. single_review, agreement_checked, adjudicated.
- `notes`: non-identifying capture notes.

Never store participant names, contact details, or identity keys in this public manifest. Keep identifiable videos and consent records in controlled storage.

## Run
```bash
python scripts/audit_dataset.py --manifest data/annotations/dataset_manifest.csv --minimum-test-participants 3 --output outputs/dataset_audit.json
```

Exit code is 1 when structural errors are found; warnings produce a report but do not fail the command. The default test-participant threshold is a configurable review warning, not a claim of statistical power or a universal sample-size requirement.

## Report interpretation
- **errors:** duplicate sessions, invalid splits, participant leakage, invalid FPS.
- **warnings:** missing metadata, absent test split, low participant coverage, or missing audit columns.
- **capture_condition_coverage:** counts of declared categories, including UNSPECIFIED.
- **split_summary:** sessions and unique participants in each split.

Use the coverage counts to identify gaps (for example, only front-view recordings or no high-occlusion cases). These are only as reliable as the metadata entered by the team.

## Limitations
The audit does not inspect actual image quality, infer occlusion from video, verify consent or dataset licenses, assess demographic representativeness, or calculate statistical power. A clean report means the manifest passed these checks, not that the dataset is scientifically sufficient. Dataset acceptance still requires human review and a documented protocol.
