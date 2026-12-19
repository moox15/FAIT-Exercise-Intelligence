# UI-PRMD Vicon feature extraction

This stage transforms paired Vicon position and angle files into a frame-level
CSV while retaining the source measurements and documenting derived features.

## Run

```bash
python -m src.ingestion.ui_prmd_features \
  --positions data/external/ui_prmd/m01_s01_e02_positions.txt \
  --angles data/external/ui_prmd/m01_s01_e02_angles.txt \
  --output-dir outputs/ui_prmd
```

Outputs:
- `*_vicon_features.csv`: one row per frame;
- `*_vicon_summary.json`: provenance, dimensions, and interpretation limits.

## Features

- all 39 marker XYZ coordinates (mm);
- per-marker XYZ velocities (mm/s), with nominal 100 Hz sampling;
- all 39 joint Euler Y/X/Z components (degrees), preserved without conversion;
- geometric distances between selected knee/ankle/heel/toe markers;
- left/right knee-marker and ankle-marker separation.

## Boundaries

The feature set deliberately does **not** infer anatomical knee or hip flexion
angles from Euler components, assign movement-quality labels, or train a
classifier. Marker distances are not joint angles. Axis labels remain x/y/z;
the script does not assume which global axis is vertical. The first-frame
velocities are initialized to zero and should be treated as unavailable for
temporal interpretation.

Each row is a feature vector, not an independent participant sample. All
recordings from one participant must remain in a single train/validation/test
split. UI-PRMD's "incorrect" folder is a coarse source category, not a
fine-grained error label or clinical diagnosis.
