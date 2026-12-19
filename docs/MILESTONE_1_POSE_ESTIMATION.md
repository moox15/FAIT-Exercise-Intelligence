# Milestone 1 — Pose Estimation Proof of Concept

## Goal
Run MediaPipe Pose Landmarker on a webcam or local video, visualize the detected skeleton, and optionally export timestamped normalized landmarks to JSONL.

## Requirements
- Python 3.10–3.12 recommended for the initial prototype.
- Webcam or local video file.
- Internet access once to download the model asset.
- Windows, macOS, or Linux with a working OpenCV display environment.

## Setup (Windows PowerShell)

```powershell
# From the repository root
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

python scripts/download_pose_model.py
python src/pose_demo.py --source 0
```

If PowerShell blocks activation, run:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Run with a video file

```powershell
python src/pose_demo.py --source "data/sample.mp4" --output "outputs/sample_landmarks.jsonl"
```

For webcam capture with export:
```powershell
python src/pose_demo.py --source 0 --output "outputs/webcam_landmarks.jsonl"
```

Press **Q** or **Esc** to stop.

## Output format
One JSON object per detected-pose frame. Each record includes frame index, timestamp, provider, landmark schema, coordinate space, and landmark coordinates. Frames with no detected pose are currently not written; this will be expanded in a later schema revision to include explicit no-pose records.

## Acceptance checklist
- [ ] Dependencies install in a clean virtual environment.
- [ ] Model download completes and file exists under `models/`.
- [ ] Webcam opens successfully.
- [ ] Skeleton appears on a visible person.
- [ ] No-pose frames do not crash the loop.
- [ ] Q/Esc closes the camera cleanly.
- [ ] JSONL output parses line-by-line.
- [ ] Landmark count is 33 for each detected pose.
- [ ] Frame timestamps are strictly increasing.

## Known limitations
- This is a pose-visualization proof of concept, not an exercise classifier.
- It does not calculate joint angles or count repetitions yet.
- It uses one detected person.
- Webcam mirroring and left/right interpretation must be tested before exercise-specific logic is added.
- Model confidence values and 2D image coordinates are not ground-truth biomechanics.
