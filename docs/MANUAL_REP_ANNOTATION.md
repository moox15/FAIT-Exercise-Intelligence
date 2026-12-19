# Manual Rep Annotation Tool

## Purpose
Create manual ground-truth timestamps for complete repetitions on the original video timeline. This tool labels repetition completion only; it does not assess movement quality or exercise safety.

## Install and run
Open Anaconda Prompt in the repository root:
```bash
pip install -r requirements.txt
python scripts/annotate_reps.py --video data/videos/squat_001.mp4 --output data/annotations/squat_001.csv
```

OpenCV displays the video frame-by-frame. Use:
- **SPACE**: mark the current frame as a completed repetition.
- **Z**: remove the latest timestamp (largest timestamp).
- **J / L**: move backward / forward by one frame.
- **A / D**: move backward / forward by ten frames.
- **Q**: save and quit.

Use `--step-frames 5` to make J/L move five frames at a time. The tool converts the current frame index to milliseconds using the video's reported FPS. Existing CSV annotations are loaded and can be continued. Every change is saved immediately.

## Annotation convention
Mark the frame where the participant has returned to the agreed top/start position after a complete repetition. Do not label partial repetitions. Use the same definition across annotators and sessions. If the exact completion frame is ambiguous due to occlusion or video quality, flag the clip for review rather than guessing.

The output CSV contains the same `rep_completion_timestamp_ms` column consumed by the single-session and multi-session evaluators.

## Quality control
- Review each video independently of model predictions when possible to reduce confirmation bias.
- Have a second reviewer annotate a subset and resolve disagreements before scoring.
- Record annotator, protocol version, video source, consent/permission, camera view, and FPS in the dataset register.
- Store identifiable videos and participant identity keys in access-controlled storage. Do not commit them to this public repository.
- The frame-to-time conversion assumes a constant frame rate as reported by OpenCV. Variable-frame-rate media may require a timestamp-aware preprocessing workflow; verify timestamps before using such videos for evaluation.

## Limitations
This is a keyboard-based frame annotation utility, not an expert form-rating tool. Labels are only as reliable as the video and annotation protocol. Ground-truth labels do not establish biomechanical correctness or clinical safety.
