# Safety and Validation

## 1. Safety boundary

FAIT Exercise Intelligence is a movement-analysis component, not a medical device or diagnostic service. It must not diagnose injury, prescribe treatment, or claim to prevent injury.

## 2. Abstain rather than guess

Return an unavailable or uncertain assessment when:
- Required landmarks are missing or occluded.
- Landmark confidence is below the exercise-specific minimum.
- Camera view is unsupported.
- The exercise is not recognized confidently.
- Movement phase is ambiguous.
- The sequence is too short or incomplete.
- Input quality is outside validated conditions.

## 3. Feedback severity

Use carefully defined categories, for example:
- Informational: neutral observation.
- Coaching cue: low-risk technique reminder supported by the exercise definition.
- Caution: stop or pause automated assessment and seek appropriate human guidance when the system cannot assess reliably or the user reports discomfort.
- Block: reserved for the existing FAIT safety policy and must not be overridden by this component.

The exact policy and user wording must be reviewed with the FAIT safety owner.

## 4. No universal ideal angles

Do not treat a single knee, hip, elbow, or shoulder angle as universally correct. Assessment depends on exercise intent, individual anatomy, mobility, load, skill, camera viewpoint, and the phase of movement. Any threshold must have a documented rationale and validation scope.

## 5. Human review
Any criterion presented as a safety-critical or rehabilitation judgment requires qualified expert review. Expert disagreement should be documented rather than hidden.

## 6. Evaluation design
- Split data by participant and preferably by recording session.
- Keep all frames from a participant/session in one split.
- Evaluate each exercise and camera view separately.
- Report per-class metrics and confidence calibration.
- Test occlusion, lighting, camera placement, frame drops, and different body proportions.
- Measure false reassurance and false alarms, not just average accuracy.
- Maintain an explicit unsupported-input test set.

## 7. Privacy and consent
- Obtain informed consent for collection and intended use.
- Minimize raw video collection.
- Define access controls and retention/deletion procedures.
- Avoid committing raw video or sensitive participant metadata to Git.
- Pseudonymize participant identifiers.
- Document any third-party dataset restrictions.

## 8. Integration rule
The analysis engine may propose observations. The FAIT safety layer remains authoritative. No model output, confidence score, or user interface state may bypass a safety block or caution decision.
