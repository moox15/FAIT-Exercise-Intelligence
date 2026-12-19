# Experimental Squat Phase and Rep Tracking — v0.1

## Input signal
The state machine receives the mean of left and right 3D world knee angles. Both knee angles must be valid in a frame; otherwise the temporal sequence is reset and no rep is counted.

## Phases
- waiting_for_top: wait for top position.
- ready: top position observed; wait for descent.
- descending: descent started.
- bottom: bottom threshold reached.
- ascending: ascent observed; return to top completes a repetition.

Only a complete top → descent → bottom → ascent → top cycle increments the count. Partial cycles, invalid frames, non-monotonic timestamps, and long observation gaps do not count.

## Draft thresholds
Configurable defaults: top 160°, descent start 145°, bottom 110°, ascent start 125°. These are engineering defaults for pipeline testing only, not universal biomechanical limits or coaching standards. They require calibration against annotated recordings.

## Temporal guards
Median smoothing window 3; minimum repetition duration 500 ms; observation gaps over 500 ms reset the in-progress cycle; invalid bilateral angles reset the cycle.

## Output and limitations
Each frame JSONL record includes `rep_tracking` with phase, count, event, and smoothed angle. This is experimental repetition tracking only. It does not score technique, diagnose risk, or provide corrective advice. Subject-independent validation on annotated videos is required.

## Tests
Synthetic tests cover complete cycles, partial reps, invalid observations, too-short cycles, long gaps, and non-monotonic timestamps. Run `python -m pytest -q`; local execution is pending.
