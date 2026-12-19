# System Architecture

## 1. Component boundaries

| Component | Responsibility | Must not do |
|---|---|---|
| Input adapter | Read camera/video frames and timestamps | Infer exercise quality |
| Capture quality gate | Check framing, lighting, visibility, and view suitability | Guess missing joints |
| Pose adapter | Run MediaPipe or another pose backend | Decide whether form is safe |
| Landmark validator | Check confidence, missing points, jumps, and plausibility | Silently repair all invalid data |
| Feature extractor | Calculate angles, distances, temporal features | Apply universal ideal-angle rules |
| Exercise recognizer | Predict supported exercise class | Force a class when uncertain |
| Phase/rep engine | Track movement phases and cycles | Count incomplete cycles as complete |
| Exercise assessor | Apply reviewed exercise-specific criteria | Make medical diagnoses |
| Feedback composer | Convert supported findings into concise cues | Invent a finding without evidence |
| Safety gate | Enforce FAIT safety policy | Be bypassed by model confidence |
| Session store | Persist approved session metadata | Retain raw video without policy/consent |

## 2. Data flow

1. Capture frame and timestamp.
2. Verify camera framing and supported view.
3. Estimate pose.
4. Validate landmark presence, visibility, and temporal continuity.
5. Transform coordinates into a documented reference frame.
6. Extract per-frame kinematic features.
7. Aggregate features over a time window.
8. Recognize exercise and phase.
9. Apply exercise-specific rules/models.
10. Pass candidate feedback through FAIT safety controls.
11. Return result with confidence, provenance, and abstention status.

## 3. Coordinate spaces

Keep these coordinate systems distinct:
- Image-normalized coordinates
- Pixel coordinates
- Pose world coordinates emitted by the pose model
- Exercise-local normalized coordinates derived by this project

Every feature must record its coordinate space. Do not compare values from different spaces without an explicit transform.

## 4. Temporal processing

A frame is not a movement. Most exercise interpretation requires a sequence. Use timestamp-aware windows and handle dropped frames. Smoothing must not introduce unacceptable delay or shift phase boundaries.

## 5. Initial deployment shape

Prototype:
- Python process
- OpenCV capture
- MediaPipe Pose Landmarker
- NumPy feature calculations
- JSONL/CSV debug output

Later service boundary:
- FastAPI endpoint or streaming interface
- Typed schemas for pose and assessment payloads
- Explicit model/rule version fields
- Health checks and structured logs

## 6. Failure behavior

Return an explicit unavailable/uncertain result when:
- Person is not detected
- Required joints are occluded
- Camera view is unsupported
- Frame rate is too low or unstable
- Exercise class confidence is below threshold
- Required phase sequence is incomplete
- Inputs are outside validated conditions

## 7. Performance targets

Targets will be set after profiling the actual target device. Measure end-to-end latency, not just pose inference. Track CPU/GPU usage, memory, dropped frames, and thermal behavior.
