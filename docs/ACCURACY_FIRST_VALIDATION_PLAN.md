# Accuracy-First Engineering and Validation Plan

## 1. Product rule
FAIT must prefer a correct abstention over a confident but unsupported answer. A detected pose is not proof that the exercise was understood or assessed correctly.

## 2. Separate quality dimensions
Never collapse these into one "AI accuracy" number:
- **Pose quality:** landmark localization, visibility, stability, and temporal continuity.
- **Exercise selection:** the selected exercise ID is explicit user input in the first release.
- **Phase detection:** correct temporal phase labels against independently annotated sequences.
- **Rep counting:** exact-count agreement and mean absolute error on complete sessions.
- **Form indicators:** precision, recall, calibration, and false-feedback rate for each indicator.
- **Runtime robustness:** latency, dropped frames, camera compatibility, and failure handling.

## 3. Confidence and abstention
Every stage must have its own validity checks. If required landmarks are missing, occluded, unstable, or outside the validated view, mark the relevant feature invalid. If the movement phase is ambiguous, do not increment the rep counter. If evidence for a form indicator is insufficient, return "cannot assess" rather than positive or negative feedback.

Confidence values must be calibrated against held-out participant data. Do not present raw MediaPipe visibility as the confidence that a coaching conclusion is correct.

## 4. Exercise-by-exercise release gates
An exercise cannot be marked supported just because it appears in the selection list. Before enabling automated assessment it must have:
1. A versioned exercise definition and declared supported camera views.
2. Documented required landmarks and feature calculations.
3. A reviewed annotation protocol and labelled sequences.
4. Unit tests for geometry and state transitions, including edge cases.
5. Participant-independent evaluation data.
6. Per-view and per-subgroup metrics with error analysis.
7. A documented abstention policy and known limitations.
8. Qualified expert review for coaching claims that need it.
9. A versioned validation report and explicit release approval.

Until all gates pass, the UI must label the exercise as experimental and disable claims of form correctness.

## 5. Evaluation protocol
- Split by participant, not by randomly sampled frames. Keep sessions from the same participant in one split where feasible.
- Keep a final untouched test set.
- Include different body proportions, experience levels, clothing, lighting, camera distances/heights, and supported views.
- Include occlusion, partial visibility, motion blur, camera movement, frame drops, pauses, partial reps, and direction reversals.
- Compare predictions with independent human annotations; record disagreements.
- Report sample counts and confidence intervals, not only point estimates.
- Track false reassurance and false alarms separately.
- Evaluate each exercise and camera view independently. Do not generalize a result from one exercise/view to all exercises.
- Re-test after changing pose model, preprocessing, thresholds, exercise definitions, or feedback logic.

## 6. Initial release policy
The first UI asks the user to select the exercise. Automatic exercise recognition is out of scope until separately validated. The initial squat entry is a draft catalog definition only; it is not a validated form assessor. Pose visualization and landmark export are research utilities, not a form-quality score.

## 7. Reporting
Every validation report should identify:
- Dataset/source and permission basis
- Participant/session counts and demographics when ethically collected
- Camera and recording protocol
- Annotation instructions and reviewer qualifications
- Software, pose model, and exercise-definition versions
- Metrics, confidence intervals, subgroup results, and failure cases
- Abstention rate and false-feedback rates
- Limitations and exact supported operating conditions
