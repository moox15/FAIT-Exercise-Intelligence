# Joint Angles Reference

## 1. Purpose

This document defines how FAIT will calculate and document joint-angle features. It does **not** define universal ideal angles or medical recommendations.

## 2. Three-point angle

For points A, B, C, calculate the angle at B:

`u = A - B`  
`v = C - B`

`angle = arccos( clamp( dot(u,v) / (||u|| ||v||), -1, 1 ) )`

Convert radians to degrees for display. Return invalid when a vector has near-zero length or any required landmark is invalid.

## 3. Common landmark triplets

| Feature | A | Vertex (B) | C |
|---|---|---|---|
| Left elbow | Left shoulder | Left elbow | Left wrist |
| Right elbow | Right shoulder | Right elbow | Right wrist |
| Left shoulder proxy | Left elbow | Left shoulder | Left hip |
| Right shoulder proxy | Right elbow | Right shoulder | Right hip |
| Left hip proxy | Left shoulder | Left hip | Left knee |
| Right hip proxy | Right shoulder | Right hip | Right knee |
| Left knee | Left hip | Left knee | Left ankle |
| Right knee | Right hip | Right knee | Right ankle |

These are geometric proxies based on available landmarks. They are not full anatomical joint coordinate systems.

## 4. Important limitations

- A 2D projected angle changes with camera viewpoint.
- Out-of-plane rotation can make a joint appear more or less flexed.
- MediaPipe world landmarks are model estimates, not motion-capture ground truth.
- Landmark confidence and occlusion must be considered.
- Left/right naming follows the model's landmark convention; validate with mirrored camera input.
- A single static frame cannot reliably describe dynamic control, speed, or stability.
- Do not compare measurements from different camera views as if they were equivalent.

## 5. Per-feature metadata

Every angle record should include:
- feature_id
- timestamp_ms
- angle_degrees or null
- coordinate_space
- source_landmark_ids
- minimum_required_confidence
- measured_confidence
- valid flag
- invalid_reason
- view_id
- algorithm_version

## 6. Exercise-specific requirements

Each exercise definition must identify which angles are relevant and why. It must also state camera-view requirements, phase context, and any expert-reviewed criteria. Thresholds must be supported by an explicit source or validation study and must be treated as context-specific.

## 7. Example JSON

```json
{
  "feature_id": "left_knee_angle",
  "timestamp_ms": 1250,
  "angle_degrees": 92.4,
  "coordinate_space": "mediapipe_world",
  "source_landmark_ids": [23, 25, 27],
  "measured_confidence": 0.96,
  "valid": true,
  "invalid_reason": null,
  "view_id": "left_side",
  "algorithm_version": "angle-v0.1"
}
```

The values above are illustrative only.
