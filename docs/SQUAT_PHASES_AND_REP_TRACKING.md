# Experimental Squat Phase and Rep Tracking — v0.2

## Input signal
The state machine receives the mean of left and right 3D world knee angles. Both knee angles must be valid in a frame; otherwise the temporal sequence is reset and no rep is counted.

## Explicit phase vocabulary
The active phase labels now align with the manual phase annotation vocabulary:
- `waiting_for_top`: initialization/recovery state; not a scored movement phase.
- `setup`: first stable top position before a repetition.
- `descent`: downward movement after crossing the descent-start threshold.
- `bottom_transition`: lowest-position region after crossing the bottom threshold.
- `ascent`: upward movement after crossing the ascent-start threshold.
- `return_to_top`: top position reached after an attempted/complete repetition; remains active until the next descent begins.

A completed repetition increments exactly once on the ascent-to-top transition. Remaining at the top does not increment the count again. A descent that returns to top before reaching the bottom is marked `descent_aborted` and is not counted. Too-short cycles are rejected but still transition to `return_to_top`.

## Draft thresholds
Configurable defaults: top 160°, descent start 145°, bottom 110°, ascent start 125°. These are engineering defaults for pipeline testing only, not universal biomechanical limits or coaching standards. They require calibration against independently annotated recordings.

## Temporal guards
Median smoothing window 3; minimum repetition duration 500 ms; observation gaps over 500 ms reset the in-progress cycle; invalid bilateral angles reset motion tracking to `waiting_for_top`. The cumulative repetition count is retained across invalid-frame resets.

## Output
Each frame JSONL record includes `rep_tracking.phase`, `rep_tracking.event`, `rep_tracking.rep_count`, and `state_machine_version=0.2`. Phase labels are compatible with manual labels for setup/descent/bottom-transition/ascent/return-to-top; `waiting_for_top` is an initialization state and should remain unmapped.

## Limitations
This is experimental phase and repetition tracking only. It does not score technique, diagnose risk, or provide corrective advice. Thresholds and phase boundaries require validation on independently annotated, participant-held-out videos. The output must not bypass the FAIT safety gate.

## Tests
Synthetic tests cover phase entry, complete and repeated cycles, partial and aborted cycles, invalid observations, too-short cycles, long gaps, and non-monotonic timestamps. Local execution status must be recorded separately.
