# UI-PRMD Vicon ingestion

## Scope

The first adapter targets **m01 (Deep Squat)** recordings from the Vicon sensor.
UI-PRMD stores each frame as 117 comma-separated values: 39 triplets.

The source paper specifies:
- Vicon marker positions are Cartesian XYZ coordinates in millimetres.
- Vicon joint orientations are Euler YXZ triplets in degrees.
- Vicon recording rate is 100 Hz.
- Position and angle triplet ordering is defined in Table 2 of Vakanski et al. (2018).

## Implementation

`src/ingestion/ui_prmd_vicon.py` provides:
- strict finite numeric parsing and 117-column validation;
- explicit ordered marker and joint names;
- XYZ decoding for positions;
- Y-X-Z decoding for Euler angle measurements;
- paired-file frame-count validation and a provenance summary.

Example:

```python
from src.ingestion.ui_prmd_vicon import (
    read_ui_prmd_file, decode_positions, decode_angles, inspect_pair,
)

positions = read_ui_prmd_file("m01_s01_e02_positions.txt")
angles = read_ui_prmd_file("m01_s01_e02_angles.txt")
summary = inspect_pair(
    "m01_s01_e02_positions.txt",
    "m01_s01_e02_angles.txt",
)
position_frames = decode_positions(positions)
angle_frames = decode_angles(angles)
```

## Important interpretation limits

- Row-index timestamp alignment is provisional unless the source recording timestamps are supplied. The adapter derives nominal timestamps from the documented 100 Hz Vicon rate.
- Euler components for a joint are not automatically anatomical knee/hip flexion angles. Do not treat a single component as a validated joint angle without confirming the coordinate-frame convention and a biomechanical derivation.
- Marker positions are raw Vicon marker coordinates, not MediaPipe landmarks. Do not map marker names directly to MediaPipe's 33-landmark schema.
- The source dataset's "incorrect" category means intentionally suboptimal movement examples; it is not a clinical diagnosis and does not provide fine-grained error labels.
- No correct/incorrect user-facing verdict or training label is created by this adapter.

## Source

Vakanski, A., Jun, H.-p., Paul, D., & Baker, R. (2018). *A Data Set of Human Body Movements for Physical Rehabilitation Exercises*. Data, 3(1), 2. https://doi.org/10.3390/data3010002
