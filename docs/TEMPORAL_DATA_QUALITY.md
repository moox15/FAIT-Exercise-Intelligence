# Temporal Data Quality Audit v0.1

## Purpose

The temporal audit is a read-only quality screen for canonical
`fait_pose_frame_v1` JSONL. It describes timestamp cadence, frame-index gaps,
pose availability, and optional expected-landmark coverage. It does not change
records or decide whether a movement-quality indicator is scientifically valid.

## Run

Basic audit, without assuming a constant frame rate:

```bash
python scripts/audit_pose_stream.py --input outputs/session.canonical.jsonl --output outputs/session.temporal_audit.json
```

Only add explicit constraints when they are justified by source metadata or a
declared application requirement:

```bash
python scripts/audit_pose_stream.py --input outputs/session.canonical.jsonl --expected-fps 30 --fps-tolerance-ratio 0.15 --max-gap-ms 100 --expected-landmarks left_hip,right_hip,left_knee,right_knee,left_ankle,right_ankle --minimum-landmark-coverage 0.9 --output outputs/session.temporal_audit.json
```

- `--expected-fps` enables a comparison against the supplied source cadence.
- `--fps-tolerance-ratio` is a caller-selected relative tolerance, default 0.20.
- `--max-gap-ms` is an explicit interval limit; no universal value is assumed.
- Expected landmark names and a minimum coverage ratio are optional and must be
  selected for the actual downstream feature requirements.

## Interpretation

- `insufficient_data`: fewer than two usable frame records.
- `review_required`: an observable frame-index discontinuity, pose-missing
  frame, ordering issue, or explicitly configured cadence/coverage check failed.
- `stream_usable_for_measurements`: no configured or directly observable
  quality issue was found. This is not exercise-specific validation, anatomical
  validation, or permission to provide coaching feedback.

The report includes median and 95th-percentile timestamp intervals and a
coefficient of variation. Without an expected FPS, cadence variation is
descriptive only. Variable-frame-rate sources should retain their presentation
timestamps; do not replace them with a synthetic constant-FPS timeline.

A frame-index gap is evidence of missing indices in the supplied stream, not
proof that the source video dropped frames. A timestamp gap alone also cannot
prove dropped frames. The audit never interpolates, resamples, smooths, or
reorders observations.

## Safety and limitations

This audit does not override FAIT's independent safety gate, movement-quality
eligibility gate, or evidence requirements. A usable stream does not establish
that landmarks are anatomically equivalent, visible enough for a particular
joint, or accurate enough for a particular exercise. Keep original source
records and provenance; use this report as a diagnostic artifact only.


## In-app integration

The Streamlit video workflow builds a minimal canonical quality record for each
processed frame using the named MediaPipe world landmarks used by the
kinematics path. Frames without usable world landmarks are marked unavailable
for measurement quality even if image-space pose points were drawn. The full
session is audited after processing.

When the result is not `stream_usable_for_measurements`, the UI suppresses
rep-count output, repetition summaries, and joint-angle displays for that
session. The annotated video and original landmark JSONL remain available for
inspection. A separate JSON report is downloadable. This session-level gate
does not rewrite the JSONL, alter the independent safety gate, or validate
exercise form. The current app timestamp generation still uses a constant-FPS
timeline; variable-frame-rate support requires timestamp-aware decoding.


For the current squat kinematics path, the in-app audit additionally requires
all eight named landmarks used by the four angle triplets:
left/right shoulder, hip, knee, and ankle. The configured mean coverage
threshold is 1.0 for this initial conservative gate. This is a declared
requirement of the current feature set, not a universal threshold for other
exercises or future indicators. If a different exercise is selected, its
required landmark set must be defined separately.


## Landmark confidence gate v0.1

The in-app squat audit checks visibility for the same eight required landmarks
used by the current angle feature set. It requires each landmark to expose a
valid visibility value and meet the explicitly configured minimum of 0.5.
This aligns the session-level gate with the existing angle calculator's
visibility cutoff. Missing visibility is not treated as high confidence:
the session is sent for review. Low visibility and missing visibility are
reported separately with frame and landmark references.

Presence confidence is supported as an optional audit criterion, but is not
required by the current app because the current kinematics path explicitly
uses the visibility threshold. No confidence values are invented, imputed,
or averaged across joints to hide a low-confidence required landmark.
These are operational settings for this current prototype, not universal
biomechanical thresholds.


Provider adapter inputs are also checked for finite coordinates and valid
optional confidence values. A supplied visibility/presence value outside [0, 1]
or a non-finite coordinate is rejected as malformed source data; it is never
silently normalized or replaced.
