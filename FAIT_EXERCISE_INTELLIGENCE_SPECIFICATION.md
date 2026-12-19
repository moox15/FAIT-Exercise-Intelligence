# FAIT Exercise Intelligence — Technical Specification

**Document status:** Draft v0.1  
**Project:** FAIT Exercise Intelligence  
**Purpose:** Define the research, data, software, machine-learning, validation, and safety requirements for a scalable movement-analysis engine.

---

## 1. Vision and objectives

FAIT Exercise Intelligence aims to interpret human movement from camera-based pose data and produce useful, evidence-aware exercise feedback. The long-term scope includes strength training, bodyweight training, cardio, yoga, Pilates, sports movement, and selected rehabilitation exercises.

### Primary objectives
1. Estimate body pose reliably from supported camera views.
2. Convert pose landmarks into interpretable kinematic features.
3. Recognize supported exercises and their movement phases.
4. Count repetitions when the movement has a countable cycle.
5. Assess selected movement-quality indicators using exercise-specific criteria.
6. Communicate uncertainty and avoid feedback when evidence is insufficient.
7. Support new exercises through versioned definitions and test data.
8. Integrate with the wider FAIT application without bypassing its existing safety controls.

### Non-goals for the initial release
- Diagnosing injuries or medical conditions.
- Prescribing rehabilitation or treatment.
- Claiming universal ideal joint angles.
- Guaranteeing injury prevention.
- Supporting every exercise before it has been researched and validated.
- Treating a 2D camera estimate as a laboratory-grade biomechanical measurement.

## 2. Core terminology

| Term | Definition |
|---|---|
| Landmark | Estimated keypoint on the body |
| Pose | Set of landmarks for one person at one time |
| Kinematic feature | Derived measurement such as joint angle or velocity |
| Repetition | One complete movement cycle |
| Movement phase | State such as setup, eccentric, bottom, concentric, or finish |
| Form indicator | A measurable criterion associated with a specific exercise |
| Feedback | User-facing cue generated from supported evidence |
| Confidence | Estimate of reliability for a detection or conclusion |
| Reference execution | Reviewed example used for comparison or training |

## 3. High-level system pipeline

`Video → Quality Gate → Pose Estimation → Landmark Validation → Feature Extraction
→ Exercise/Phase Recognition → Exercise-Specific Assessment → Safety Gate → Feedback`

Every stage must expose status and confidence. A downstream stage must not silently convert missing or low-quality input into a confident result.

## 4. Pose estimation

### Initial candidate
MediaPipe Pose Landmarker is the first implementation candidate. Its documented output includes 33 pose landmarks in normalized image coordinates and 3D world coordinates. Landmark visibility/presence information should be retained where available.

Official documentation: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker

### Required handling
- Preserve source timestamp and frame index.
- Preserve coordinate-space metadata.
- Preserve visibility/presence confidence.
- Detect missing, out-of-frame, or implausible landmarks.
- Track camera orientation and view label where known.
- Do not assume world landmarks are equivalent to motion-capture ground truth.
- Compare Lite/Full/Heavy variants on latency and quality before selecting a deployment model.

## 5. Landmark and feature processing

### Landmark validation
- Reject or flag low-confidence landmarks.
- Apply temporal smoothing only after measuring its latency and phase-distortion effects.
- Detect sudden jumps and impossible velocities.
- Mark occlusion and partial-body visibility.
- Keep raw and processed values separately for debugging.

### Feature families
1. Joint angles: elbow, shoulder, hip, knee, ankle, and other exercise-relevant joints.
2. Segment orientation: trunk, thigh, shank, upper arm, forearm.
3. Distances and ratios: stance width, hand/foot spacing, normalized segment distances.
4. Symmetry: left/right differences where both sides are visible and comparable.
5. Temporal features: angular velocity, acceleration, hold duration, phase duration.
6. Range of motion: observed range over a complete or partial movement cycle.
7. Stability indicators: landmark jitter and base-of-support movement proxies.

Features must include units, coordinate space, validity, and confidence.

## 6. Exercise library

Each exercise must have a versioned definition containing:
- Stable exercise ID and display names
- Category and movement pattern
- Equipment and load assumptions
- Required camera views
- Required landmarks and features
- Movement phases and transition logic
- Rep-counting policy
- Form indicators and their evidence source
- Known limitations and contraindications for automated interpretation
- Reference videos/records and annotation provenance
- Validation status and supported software versions

An exercise is not considered supported merely because it has been added to a dropdown or taxonomy.

## 7. Movement-phase and repetition analysis

Use temporal state machines as a transparent baseline. A typical strength exercise may use setup → eccentric → transition/bottom → concentric → completion. Not all exercises follow this pattern; holds, cyclic cardio, yoga transitions, and unilateral exercises require different phase definitions.

Rep counting must:
- Require a valid sequence of phase transitions.
- Avoid counting partial movements unless the exercise definition explicitly allows it.
- Handle pauses and direction reversals.
- Avoid double counting from landmark jitter.
- Expose an uncertain/partial status when the cycle is incomplete.

## 8. Movement-quality assessment

Assessment must be exercise-specific. A single angle threshold cannot represent correct form across all people, camera views, loads, and training goals.

Each criterion should define:
- What is measured
- Which landmarks/features are required
- Which camera views are valid
- How confidence is calculated
- What range or pattern is considered acceptable and why
- Whether the criterion is descriptive, coaching-oriented, or clinically reviewed
- What conditions require abstention

Prefer graded indicators and personalized baselines over rigid pass/fail thresholds when evidence supports that approach.

## 9. Machine-learning strategy

Start with interpretable baselines:
- Rule-based phase detection
- Feature-based exercise classification
- Simple supervised classifiers for narrowly defined tasks

Only evaluate temporal deep-learning models (e.g., 1D CNN, recurrent models, temporal transformers) when dataset size, diversity, labels, and validation design justify them.

Separate tasks:
- Exercise recognition
- Phase recognition
- Rep counting
- Form-indicator detection
- Overall quality estimation

Do not train one opaque model to produce all outputs without task-specific evaluation.

## 10. Dataset strategy

Use public datasets only after reviewing:
- License and permitted uses
- Download and redistribution terms
- Participant consent and privacy provisions
- Dataset population and demographic coverage
- Sensor and coordinate conventions
- Exercise labels and annotation protocol
- Whether correct/incorrect examples are available
- Whether clinical/expert scores exist
- Train/test subject separation
- Compatibility with the selected pose representation

Candidate research datasets are documented in `docs/DATASET_RESEARCH.md`. Public datasets are likely to be complementary rather than a complete solution for all fitness categories.

## 11. Data collection and annotation

FAIT-specific collection should use a written protocol:
- Informed consent and clear purpose
- Voluntary participation and withdrawal process
- No collection of identifying video unless necessary and explicitly consented
- Secure storage and retention policy
- Multiple body types, skill levels, clothing, lighting, camera heights, and views
- Expert review for any form-quality labels
- Separate labels for observed movement and evaluator interpretation
- Annotation disagreement tracking

Never label an execution "unsafe" solely because it differs from a single reference pose.

## 12. Output contract

Every assessment response should contain:
- Exercise ID and model/rule version
- Timestamp and sequence identifier
- Exercise/phase prediction
- Rep count and whether it is complete
- Feature values with units and validity
- Detected indicators with evidence and confidence
- Feedback text and severity category
- Abstention reason when assessment is unavailable
- Safety-gate decision

## 13. Integration with FAIT

The repository is developed independently. Integration should occur through a documented interface, not by copying experimental logic into the main application.

Requirements:
- Keep pose inference and analysis modular.
- Expose typed request/response schemas.
- Keep safety decisions in the designated FAIT safety layer.
- Never allow this engine to override a safety block or caution decision.
- Log model versions and decision provenance.
- Provide deterministic tests for rules and schema compatibility.

## 14. Validation and acceptance

Evaluate at subject level, not just random frame level. Frames from one participant/session must not leak across train and test partitions.

Metrics may include:
- Pose landmark error when ground truth is available
- Exercise classification macro-F1 and per-class recall
- Phase classification F1
- Rep-count mean absolute error
- Form-indicator precision, recall, and calibration
- Abstention rate and error rate on low-quality inputs
- Latency, throughput, and device resource use
- Performance across camera views and participant subgroups

A model is not accepted on aggregate accuracy alone. Critical error cases and confidence calibration must be reviewed.

## 15. Development milestones

1. Repository and specification baseline
2. MediaPipe pose demo and reproducible environment
3. Landmark validation and angle utilities
4. Exercise schema and first supported exercise
5. Temporal phase/rep-count baseline
6. Dataset ingestion and provenance tracking
7. Form-indicator baseline and expert review
8. Evaluation suite and robustness tests
9. API boundary and FAIT integration
10. Controlled expansion to new exercise families

## 16. Open decisions

- Python-only prototype or browser inference for the first user-facing demo?
- Which camera views are required for each initial exercise?
- Which first 5–10 exercises have adequate data and review support?
- Which datasets permit the intended research and commercial use?
- What privacy and retention policy will govern collected videos?
- Which hardware is the minimum supported runtime target?

## 17. Reference material

- MediaPipe Pose Landmarker: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker
- UI-PRMD paper: https://www.mdpi.com/2306-5729/3/1/2
- UI-PRMD dataset record: https://zenodo.org/records/23104965
- KIMORE paper: https://pubmed.ncbi.nlm.nih.gov/31217121/
- KIMORE IEEE record: https://ieeexplore.ieee.org/document/8736767

---
This specification is a technical plan, not evidence that the proposed system is already implemented, validated, or medically approved.
