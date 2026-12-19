# Squat Movement-Quality Validation Framework v0.1

## 1. Current status

This is a research protocol, not an active form assessor. The current FAIT
squat catalog entry remains draft and not validated. The framework deliberately
does not define universal "correct" knee/hip angles, squat depth targets, or
left-right symmetry tolerances.

The first implementation is an eligibility gate: it decides whether a
measurement indicator has enough documented provenance and validation evidence
to be sent to a human reviewer. It never returns a correct/incorrect movement
judgment and never enables automated coaching feedback.

## 2. Indicator lifecycle

Each candidate indicator moves through explicit states:

1. `measurement_only`: descriptive values may be exported, without judgment.
2. `draft`: a hypothesis with a written rationale and annotation protocol under development.
3. `validation_pending`: data collection and independent evaluation are underway.
4. `validated`: all release gates are documented for a narrowly defined exercise,
   population, capture setup, and camera view.
5. `retired`: superseded or found unreliable; historical reports remain traceable.

A validated indicator is only eligible for human review. Automated feedback
requires a separate product and safety approval and is not implemented here.

## 3. Initial candidate squat observations

The protocol lists knee-angle trajectory, hip-angle trajectory, bilateral
angle differences, and rep-phase timing. These are observations, not errors.
A large angle difference is not automatically a fault. A particular depth or
joint angle is not universally correct. Interpretation depends on the movement
goal, participant, load, mobility, camera view, and qualified review.

Do not add thresholds until their rationale, target population, capture
conditions, and validation method are specified and approved.

## 4. Dataset and annotation design

- Use participant-pseudonymous IDs; do not put names, faces, raw videos, or
  identifiable metadata in this public repository.
- Obtain informed consent and verify third-party dataset licenses before use.
- Keep all sessions from a participant in one split.
- Maintain development, validation, and untouched test participants.
- Use at least two independent annotators for labels that will serve as
  reference; document qualifications and the exact annotation protocol.
- Adjudicate disagreements and preserve original annotations.
- Include supported and unsupported views, occlusion, partial visibility,
  motion blur, camera movement, pauses, incomplete reps, and frame gaps.
- Keep raw videos in restricted storage with retention and deletion controls.

## 5. Evaluation report requirements

Report each indicator separately, never one blended "AI accuracy" score:
- Participant/session counts and split composition.
- Camera view, capture protocol, device, frame rate, and preprocessing version.
- Annotation protocol, reviewer agreement, disagreements, and adjudication.
- Measurement error against an appropriate reference where one exists.
- Per-condition and per-participant results, uncertainty intervals, and failure cases.
- Coverage and abstention rates.
- False reassurance and false alarm rates for any later human-reviewed label.
- Exact operating conditions and limitations.

Do not use frame-random splits. Do not tune thresholds on the final test set.
Re-run validation after changes to the pose model, feature calculation, exercise
definition, preprocessing, or annotation protocol.

## 6. Runtime eligibility gate

`src/validation/movement_quality.py` checks each indicator independently.
It requires a validated version, expert review, documented rationale,
annotation protocol, validation report, supported camera view, required feature
values, minimum valid sample counts, evidence record IDs, and a permissive
safety decision.

Any missing requirement produces `cannot_assess`. Passing the gate produces
only `eligible_for_human_review`; `automated_feedback_permitted` remains
false. A safety caution or block always prevents eligibility. This gate does
not replace the existing FAIT safety layer.

## 7. Release checklist

- [ ] Exercise definition and supported capture conditions reviewed.
- [ ] Annotation protocol versioned and pilot-tested.
- [ ] Independent annotation agreement measured and disagreements adjudicated.
- [ ] Participant-independent splits and untouched test set created.
- [ ] Dataset provenance, consent, and license documented.
- [ ] Feature-level validation and error analysis completed.
- [ ] Abstention and unsupported-input behavior evaluated.
- [ ] Qualified domain expert reviewed each proposed interpretation.
- [ ] Safety owner approved wording and integration.
- [ ] Versioned validation report and release approval published.

Until every applicable item is complete, the squat remains measurement-only.
