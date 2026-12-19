# MediaPipe Landmark Adapter and Squat Kinematics — v0.1

## Data flow
MediaPipe Pose Landmarker returns normalized image landmarks and, when available, 3D world landmarks. The adapter maps MediaPipe Pose 33 indices to stable names. Squat feature extraction consumes only world landmarks; image-plane and world-space measurements are not mixed.

## Initial features
- Left/right knee: hip → knee → ankle.
- Left/right hip: shoulder → hip → knee.
- Geometric inner angles in degrees.
- Per-landmark visibility/presence threshold (default 0.5).
- Missing points, low confidence, non-finite coordinates, and degenerate segments return invalid results.

## App integration
For every detected frame, app.py saves the original normalized landmarks, adapts world landmarks to named points, calculates bilateral knee/hip angles, and stores the output under the JSONL record's `kinematics` field. Streamlit displays the latest fully valid angle set.

## Limitations
World landmarks are model estimates, not motion-capture ground truth. These features do not detect squat phases, count repetitions, judge form, or generate coaching advice. No universal ideal-angle thresholds are applied. If world landmarks are absent, angles remain unavailable; no image-coordinate fallback is used. Local test execution remains pending.
