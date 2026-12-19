# Squat Reference Data Collection and Review Protocol v0.1

## 1. Status and purpose

This protocol defines how the team should collect and independently review a small,
controlled squat reference dataset. It is a data-collection protocol, not a coaching
standard, clinical protocol, or declaration of ideal squat technique.

The first target is descriptive reference data for pose visibility, movement phases,
and repetition boundaries. Do not label a participant's technique as medically safe,
unsafe, correct, or incorrect under this protocol.

## 2. Before recording

- Obtain informed, documented consent covering recording, analysis, storage, access,
  retention, and any intended research/demo use.
- Assign a random pseudonymous participant ID. Keep the identity-to-ID key separately
  in restricted storage; never commit it or identifiable video to this public repo.
- Explain the recording and allow the participant to stop at any time.
- Record only the minimum metadata needed for the study.
- Do not collect injury history, diagnoses, or other sensitive health details in the
  public dataset. If a later approved study needs such information, use a separate
  ethics-reviewed, access-controlled process.
- Confirm that the recording location and any bystanders are handled appropriately.

## 3. Capture setup

- Use one fixed camera for each recorded set; do not move or zoom during a set.
- Start with a side view as the initial engineering target. This view is not yet
  empirically validated for form assessment.
- Frame the full body, including feet and head, throughout the movement.
- Keep the camera stable and avoid obstructing the participant with furniture or
  other people.
- Use sufficient, even lighting and clothing that does not hide the main body joints.
- Record the actual camera view, device if known, frame rate, resolution, lighting,
  clothing visibility notes, and any occlusion.
- Keep camera placement reproducible: document approximate camera height, distance,
  and orientation as non-identifying setup metadata. Do not impose a universal
  distance or angle before pilot testing.
- Preserve the original video and its original timestamps in restricted storage.
  If transcoding is required, keep the source and record the conversion settings.

## 4. Recording procedure

1. Assign a unique session ID and verify it is linked to the pseudonymous participant ID.
2. Record a short neutral setup segment so framing and visibility can be checked.
3. Ask the participant to perform the agreed bodyweight squat task at a comfortable,
   self-selected pace. Do not coach or correct technique during the reference capture.
4. Record complete repetitions and any naturally occurring pauses. Do not pressure
   the participant to continue or perform a target number if they choose to stop.
5. If the participant stops, the camera moves, or the body becomes substantially
   occluded, record that event in the session notes.
6. Do not edit out failed detections, partial repetitions, or pauses from the source.
   They are useful for testing limitations and abstention behavior.
7. Review the recording for technical usability before adding it to an evaluation split.

## 5. Independent annotation

- Two reviewers independently annotate the same clip using the same versioned protocol.
- Reviewers must not see each other's annotations or the model's predictions before
  submitting their own labels.
- Use pseudonymous reviewer IDs.
- Mark repetition completion only when the participant has returned to the agreed
  starting/top position after a complete cycle.
- Mark uncertain or occluded boundaries as uncertain; do not guess a timestamp.
- Annotate phase intervals only when the boundaries are visually supportable.
- Keep each reviewer's original file unchanged. Never overwrite it with adjudicated data.
- Run the existing annotation-agreement tool and adjudicate every unmatched event
  using the original video and the written definition.
- Save adjudicated labels separately and retain reviewer A, reviewer B, and adjudicated
  versions for traceability.

## 6. Review vocabulary

Use only the following neutral status values in the review template:

- assessability: assessable, partially_assessable, not_assessable
- clip_quality: usable, limited, unusable
- rep_completeness: complete, partial, unclear, not_applicable
- adjudication_status: not_required, pending, resolved

Record observable facts in notes (for example, a knee landmark is occluded) rather
than interpretations (for example, the participant has poor form). This protocol
does not define form-error categories or correctness labels.

## 7. Dataset splitting and leakage prevention

- Assign participants to train, validation, or test before model development.
- Every session belonging to one participant must remain in the same split.
- Keep the final test participants untouched until evaluation is finalized.
- Do not tune state-machine thresholds or decision rules on test participants.
- Report results separately by participant and camera view where sample sizes permit.
- Treat a tiny pilot dataset as a workflow and data-quality pilot, not proof of
  generalization or statistical adequacy.

## 8. File and privacy rules

- Keep source videos, consent forms, identity keys, and reviewer identity keys outside
  the public Git repository in access-controlled storage.
- The repository may contain code, blank templates, synthetic examples, and
  non-identifying protocol documentation only.
- Use pseudonymous IDs consistently across manifests and annotations.
- Define retention and deletion procedures before collection begins.
- Check third-party dataset licenses and permitted uses before importing data.

## 9. Session acceptance checklist

- [ ] Consent and permitted use documented in the controlled study record.
- [ ] Participant and session IDs are pseudonymous and unique.
- [ ] Original source video is preserved in restricted storage.
- [ ] Camera view and capture metadata are recorded.
- [ ] Full-body visibility and clip usability have been reviewed.
- [ ] Two independent annotations are complete or uncertainty is documented.
- [ ] Annotation agreement has been checked.
- [ ] Disagreements are adjudicated and originals retained.
- [ ] Participant split is assigned and leakage checked.
- [ ] No personal or identifiable information is present in repository files.

## 10. What this protocol does not establish

A well-recorded and consistently annotated dataset does not prove that the pose
estimator is accurate, that an angle is anatomically calibrated, that a movement is
safe, or that any coaching cue is correct. Those claims require separate,
indicator-specific validation and qualified review. The FAIT safety gate remains
independent and authoritative.

## Camera view metadata for the current prototype

For the initial squat capture pilot, record the camera view as side-view target metadata. The application asks the operator to declare side, front, oblique, or unknown; only side is currently accepted by the prototype's operational gate. This is a declared protocol condition, not automatic view recognition and not evidence that the side view is scientifically validated for every squat indicator. Reviewers must independently record the observed view and note any camera movement, rotation, tilt, or framing changes. Do not infer camera orientation from the selected UI value.
