# Manual Movement-Phase Annotation

## Purpose
Create independent, time-bounded labels for squat movement phases. These labels are intended for future phase-detection evaluation. They do not assess movement quality, medical suitability, or injury risk.

## Install and run
```bash
python scripts/annotate_phases.py --video data/videos/squat_001.mp4 --output data/annotations/squat_001_phases.csv --annotator-id reviewer_pseudo_01
```

Use a pseudonymous reviewer ID. Never put a real name, email, participant identity key, or identifiable video in the public repository.

## Keyboard controls
- **1**: setup
- **2**: descent
- **3**: bottom_transition
- **4**: ascent
- **5**: return_to_top
- **B**: mark the selected phase interval start at the current frame.
- **E**: mark its end and save the interval.
- **R**: move to the next repetition index.
- **U**: undo the most recently saved interval.
- **J / L**: move backward / forward by one frame.
- **A / D**: move backward / forward by ten frames.
- **Q**: save and quit.

Intervals are half-open in interpretation: start is inclusive and end is the first frame after the phase. In this initial tool, timestamps are stored as millisecond frame times and intervals may touch but may not overlap. Gaps are permitted and should be reviewed rather than silently filled.

## Phase definitions
Use the same written protocol for all reviewers and sessions:
- `setup`: stable starting posture before a repetition begins.
- `descent`: downward movement from the start position toward the bottom.
- `bottom_transition`: brief lowest-position/transition interval before upward movement.
- `ascent`: upward movement away from the bottom.
- `return_to_top`: final return and stabilization at the agreed top position.

These are operational annotation labels, not universal biomechanical definitions. The team must agree on precise visual boundary rules before collecting evaluation labels. If a boundary is ambiguous due to occlusion, camera view, or frame quality, flag the clip for adjudication; do not guess.

## Output schema
CSV columns:
`rep_index,phase,start_ms,end_ms,annotator_id,protocol_version,notes`.

Each row is one phase interval. Repetition indices start at 1. The tool prevents overlapping intervals and invalid/zero-duration segments. It does not require all five phases to exist for every rep, so incomplete annotations remain possible and should be reviewed.

## Quality control and limitations
- Annotate from the original video, not model overlays or model-generated phase predictions, where possible.
- Use two independent reviewers on a subset, then adjudicate disagreements while preserving both original files.
- Agreement between reviewers is not proof of correctness.
- The timestamp conversion uses reported constant FPS. Variable-frame-rate videos need timestamp-aware preprocessing and verification.
- Current labels are not clinical or form-quality labels. Do not use them to generate coaching feedback or override the FAIT safety gate.
- Keep videos and identity mappings in restricted storage; commit only synthetic examples and pseudonymous metadata.
