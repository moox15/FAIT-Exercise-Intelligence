# FAIT Exercise Intelligence

An extensible movement-intelligence research and engineering project for exercise recognition, pose analysis, joint kinematics, repetition tracking, movement-quality assessment, and safe coaching feedback.

> **Status:** Documentation and research foundation. No exercise-quality model is claimed to be trained or clinically validated.

## Vision
Build a reusable engine that can support gym, bodyweight, cardio, yoga, Pilates, sports, and rehabilitation-oriented movement analysis. The system should grow by adding reviewed exercise definitions and validated data—not by hard-coding one universal angle threshold.

## Core principles
- Pose estimation is not the same as exercise understanding.
- Joint angles are measurements, not universal medical targets.
- Exercise form depends on context, camera view, individual variation, load, mobility, and the movement goal.
- Low-confidence or occluded landmarks must produce an uncertain result, not fabricated feedback.
- Safety decisions remain conservative and separate from performance scoring.
- Dataset provenance, license, consent, and label quality must be recorded.

## Planned pipeline
1. Video/image input and camera-quality checks
2. Pose estimation (initial candidate: MediaPipe Pose Landmarker)
3. Landmark normalization, confidence filtering, and temporal smoothing
4. Kinematic feature extraction (angles, distances, symmetry, velocity, range of motion)
5. Exercise identification and movement-phase detection
6. Exercise-specific quality rules and/or trained models
7. Feedback generation with confidence and safety gating
8. Session summaries and evaluation

## Repository map
- `FAIT_EXERCISE_INTELLIGENCE_SPECIFICATION.md` — master technical specification
- `docs/SYSTEM_ARCHITECTURE.md` — components and data flow
- `docs/JOINT_ANGLES_REFERENCE.md` — angle definitions and measurement caveats
- `docs/DATASET_RESEARCH.md` — candidate datasets and due diligence
- `docs/DATA_SCHEMA.md` — proposed recording and annotation schema
- `docs/SAFETY_AND_VALIDATION.md` — safety boundaries and evaluation
- `docs/DEVELOPMENT_ROADMAP.md` — staged implementation plan

## Initial technology candidates
- Python, NumPy, OpenCV
- MediaPipe Pose Landmarker
- scikit-learn; PyTorch only if sequence-model experiments justify it
- FastAPI for a future service boundary
- pytest for automated tests

Technology choices are provisional until a working baseline is benchmarked on the target hardware and camera conditions.

## Getting started
This repository currently establishes the specification and research plan. Implementation dependencies and runnable demos will be added in later milestones.

## Research references
- [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
- [UI-PRMD dataset paper](https://www.mdpi.com/2306-5729/3/1/2)
- [UI-PRMD dataset record](https://zenodo.org/records/23104965)
- [KIMORE dataset paper (PubMed)](https://pubmed.ncbi.nlm.nih.gov/31217121/)
- [KIMORE dataset paper (IEEE)](https://ieeexplore.ieee.org/document/8736767)

## License
No license has been selected yet. Dataset licenses are separate from this repository's license. Do not redistribute third-party datasets until their terms have been reviewed.
