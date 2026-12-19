# Joint Angle Engine — v0.1

## Purpose
A deterministic geometry utility that calculates the inner angle formed by three landmarks (A–vertex–C). It is independent of MediaPipe so geometry can be tested before camera integration.

## Example
~~~python
from src.kinematics import calculate_joint_angle
result = calculate_joint_angle(
    {"x": 0.2, "y": 0.3, "z": 0.0},
    {"x": 0.4, "y": 0.5, "z": 0.0},
    {"x": 0.6, "y": 0.3, "z": 0.0},
    dimensions=3, coordinate_space="mediapipe_world",
)
print(result.value_degrees if result.valid else result.reason)
~~~

## Validity behavior
- Only 2D or 3D inputs are accepted.
- Missing, malformed, NaN, or infinite coordinates return invalid output.
- A zero-length segment returns invalid output.
- Optional visibility/presence thresholding rejects points below the configured minimum.
- Missing confidence metadata is not invented and does not independently invalidate a point.
- Cosine values are clamped to [-1, 1] for floating-point stability.

## Coordinate-space rules
- image_normalized 2D coordinates are image-plane measurements and can be distorted by perspective and camera orientation.
- world / mediapipe_world 3D coordinates are model estimates, not motion-capture ground truth.
- Never compare angles across coordinate spaces without documenting the method.
- Output is the geometric inner angle in [0, 180] degrees.

## Accuracy limitations
This utility verifies geometry only. It does not establish anatomical joint-center accuracy, exercise correctness, injury risk, or a universal ideal angle. Landmark quality, camera view, occlusion, model bias, and temporal stability must be validated separately.

## Test
Run from the repository root:
~~~bash
python -m pip install pytest
python -m pytest -q
~~~

No test execution is claimed by this commit; run the suite in the project environment and record the result.
