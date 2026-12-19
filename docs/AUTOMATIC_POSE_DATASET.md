# FAIT automatic pose dataset export

The uploaded-video pipeline exports a ZIP package containing:
- `frames.jsonl`: per-frame pose, world pose, kinematics, biomechanical features, and rep-tracking events.
- `image_landmarks.csv`: indexed image-normalized landmark coordinates and confidence values.
- `world_landmarks.csv`: indexed MediaPipe world-coordinate observations when available.
- `metadata.json`: exercise, declared camera view, quality status, schema, and assessment provenance.

## Assessment and training boundary

The current project does **not** have a validated squat form classifier. Therefore the automatic assessment must return `cannot_assess`; it must not invent `correct` or `incorrect` labels from pose quality, joint angles, rep counts, or self-generated predictions.

A future exercise-specific assessor may assign a class only after its indicator definitions, reference labels, participant-independent validation, calibration, and release approval are complete. Store its model version, validation report ID, evidence, and abstention reason with every decision. The training pipeline must reject samples without that provenance.

Data-quality usable means measurements may be inspected; it does not mean the exercise was performed correctly. Uncertain samples can support pose/quality research but must not enter supervised correct-vs-incorrect training.

## Privacy

The ZIP does not include raw video or direct identity fields. Use informed consent, pseudonymous session IDs, restricted storage, and a retention/deletion policy for raw recordings. Do not commit participant videos or identity keys to Git.

## Test

```bash
pytest -q tests/test_assessment_dataset.py
```
