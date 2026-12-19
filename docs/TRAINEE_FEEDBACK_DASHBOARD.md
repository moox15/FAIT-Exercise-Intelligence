# Trainee Feedback Dashboard — v0.1

## Current trainee-facing outputs

The Streamlit result screen and annotated export expose:
- experimental completed-repetition count;
- source-video elapsed time;
- current detected squat phase;
- duration of each completed repetition and average duration;
- tracking-quality warnings;
- an optional generated WAV cue track.

The annotated video overlays the experimental repetition count and phase. A high confirmation beep is associated with a completed state-machine repetition. A lower double beep indicates a tracking/measurement interruption, not incorrect exercise form.

## Important runtime limitation

The current app is an upload-and-analyze workflow. It processes the whole uploaded video and then presents the summary and cue track. It does not yet provide live webcam processing or play cues during a real-time workout. The cue track is generated after analysis and is not synchronized as a live coach.

## Form assessment and corrective coaching

The squat catalog entry remains draft and unvalidated. Therefore:
- the system must not tell the trainee that a repetition is correct or incorrect;
- it must not play corrective posture instructions;
- it must not infer injury risk, diagnose, or prescribe a correction from joint angles;
- missing or unreliable tracking is reported as a tracking issue, not a form error.

The positive beep means only that the experimental state machine detected a complete cycle. It does not certify safe or correct technique. The tracking warning sound means only that tracking or measurement was interrupted.

## Release requirements for live coaching

Live webcam feedback requires a streaming capture/runtime path and event delivery with bounded latency. Corrective voice feedback additionally requires exercise-specific indicator definitions, expert review, reference annotations, participant-independent validation, confidence/abstention thresholds, and an independent safety gate. Do not enable form verdicts or corrective prompts before those requirements are met.
