# Provider Adapters and Landmark Topology Mapping v0.1

## Purpose

`src/ingestion/providers.py` separates source skeleton indices from FAIT landmark
names. Each provider mapping is explicit and versionable. The included adapter
covers MediaPipe Pose 33 index/name conventions. A generic indexed adapter is
available for other providers when their exact source topology is documented.

## Example

```python
from src.ingestion.providers import mediapipe_pose_33_to_fait

adapted = mediapipe_pose_33_to_fait(
    world_landmarks, coordinate_space="mediapipe_world"
)
print(adapted["mapping_report"])
```

Use the actual coordinate space of the source array. Do not pass normalized
image landmarks with a world-coordinate label. The adapter preserves source
indices in both `id` and `source_index` and does not transform coordinates.

## Mapping report

- `configured_landmark_count`: entries in the mapping configuration.
- `mapped_landmark_count`: entries successfully read.
- `missing_landmarks`: configured target names absent or malformed in source.
- `unmapped_source_indices`: source positions not used by this mapping.
- `mapping_complete`: true only when all configured entries were mapped.

Missing points are omitted and explicitly reported. They are never interpolated
or inferred. Sparse topologies may be mapped only where a defensible source
correspondence exists; unsupported target points remain missing.

## Important limitations

A matching name does not prove equivalent anatomical placement across pose
providers. Topology, landmark definitions, coordinate frames, units, model
versions, and confidence semantics require provider-specific review against
official source documentation and real exported samples. The MediaPipe mapping
does not certify measurement accuracy. No OpenPose/other-provider mapping is
included until its exact variant and topology are selected and verified.

This adapter performs no biomechanical assessment and does not alter the FAIT
safety gate or evidence-before-feedback policy.

## Confidence and coordinate validation

The provider adapters now reject non-finite coordinates and reject supplied
visibility/presence values that are non-numeric, non-finite, or outside [0, 1].
These are malformed source values, not merely missing landmarks, so the adapter
raises an explicit error rather than silently dropping the confidence field.
Absent confidence fields remain absent; downstream policy decides whether
their absence is acceptable for a particular measurement.
