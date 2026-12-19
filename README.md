# FAIT Exercise Intelligence

An extensible movement-intelligence research and engineering project for exercise recognition, pose analysis, joint kinematics, repetition tracking, movement-quality assessment, and safe coaching feedback.

> **Status:** Research prototype. Pose visualization is implemented; exercise-quality assessment is not yet trained or clinically validated.

## Run the web UI

The Arabic Streamlit interface supports both live browser-webcam pose tracking and uploaded workout-video analysis. Live Camera draws MediaPipe's 33 pose landmarks and displays experimental squat repetitions and movement phase; uploaded videos can still be exported with timestamped JSONL landmark data.

~~~bash
conda create -n fait-pose python=3.11 -y
conda activate fait-pose
pip install -r requirements.txt
python scripts/download_pose_model.py
streamlit run app.py
~~~

Open the local URL printed by Streamlit (usually http://localhost:8501).

## Manually annotate repetition ground truth

```bash
python scripts/annotate_reps.py --video data/videos/squat_001.mp4 --output data/annotations/squat_001.csv
```

Use SPACE to mark a completed repetition, Z to undo, J/L to move one frame, A/D to move ten frames, and Q to save and quit. See [the annotation guide](docs/MANUAL_REP_ANNOTATION.md) for the protocol and limitations.

## Audit dataset quality and coverage

```bash
python scripts/audit_dataset.py --manifest data/annotations/dataset_manifest.csv --minimum-test-participants 3 --output outputs/dataset_audit.json
```

The audit checks manifest completeness, capture-condition coverage, FPS values, duplicate sessions, and participant split leakage. It does not inspect video quality or certify statistical adequacy. See [the dataset audit guide](docs/DATASET_QUALITY_AUDIT.md).

## Check independent annotation agreement

Before treating manual labels as ground truth, compare two independent reviewers:
```bash
python scripts/compare_annotations.py --annotator-a data/annotations/squat_001_reviewer_a.csv --annotator-b data/annotations/squat_001_reviewer_b.csv --tolerance-ms 250 --output outputs/squat_001_agreement.json
```

Unmatched events are flagged for human adjudication. See [the annotation agreement protocol](docs/ANNOTATION_AGREEMENT.md). Agreement is not proof of correctness.

## Run the original OpenCV demo

~~~bash
python src/pose_demo.py --source 0
python src/pose_demo.py --source "data/sample.mp4" --output "outputs/sample_landmarks.jsonl"
~~~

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
- app.py — Arabic Streamlit web UI for video pose visualization and exports
- FAIT_EXERCISE_INTELLIGENCE_SPECIFICATION.md — master technical specification
- docs/ — architecture, joint-angle references, datasets, schema, safety, and roadmap

## Research references
- [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
- [UI-PRMD dataset paper](https://www.mdpi.com/2306-5729/3/1/2)
- [UI-PRMD dataset record](https://zenodo.org/records/23104965)
- [KIMORE dataset paper (PubMed)](https://pubmed.ncbi.nlm.nih.gov/31217121/)
- [KIMORE dataset paper (IEEE)](https://ieeexplore.ieee.org/document/8736767)

## License
No license has been selected yet. Dataset licenses are separate from this repository's license. Do not redistribute third-party datasets until their terms have been reviewed.


## Diagnose repetition-counting errors

```bash
python scripts/analyze_rep_errors.py --predictions outputs/session_landmarks.jsonl --ground-truth data/annotations/session_ground_truth.csv --tolerance-ms 750 --context-window-ms 1000 --output outputs/session_error_analysis.json
```

The report classifies matched, extra, and missed rep events and attaches the nearest predicted phase snapshot as diagnostic context. Current ground-truth labels contain completion timestamps only, so phase context is not ground-truth phase evaluation. See [the error-analysis guide](docs/REP_ERROR_ANALYSIS.md).


## Manually annotate movement phases

```bash
python scripts/annotate_phases.py --video data/videos/squat_001.mp4 --output data/annotations/squat_001_phases.csv --annotator-id reviewer_pseudo_01
```

Use keys 1-5 to select a phase, B/E to mark interval start/end, R for the next repetition, U to undo, and Q to save and quit. Use pseudonymous reviewer IDs and keep identifiable videos outside the public repository. See [the phase annotation guide](docs/PHASE_ANNOTATION.md).


## Evaluate movement-phase detection

Create a reviewed state-to-label mapping JSON, then run:

```bash
python scripts/evaluate_phase_detection.py --predictions outputs/session_landmarks.jsonl --ground-truth data/annotations/session_001_phases.csv --phase-map data/annotations/phase_map.json --max-gap-ms 250 --iou-threshold 0.5 --output outputs/session_phase_metrics.json
```

The report includes a frame-level confusion matrix, per-phase precision/recall/F1, interval temporal IoU, and boundary timing errors. The state mapping must be reviewed because model and manual phase vocabularies are not one-to-one. See [the phase evaluation guide](docs/PHASE_DETECTION_EVALUATION.md).


## Squat state machine v0.2

The squat state machine now emits explicit `setup`, `descent`, `bottom_transition`, `ascent`, and `return_to_top` phases. `waiting_for_top` remains an initialization/recovery state and is not scored. Use the reviewed v2 phase map at `data/annotations/phase_map_v2.json` when evaluating JSONL generated with state-machine v0.2 or later. See [the state-machine notes](docs/SQUAT_PHASES_AND_REP_TRACKING.md).


## Squat biomechanical feature measurements

The v0.1 measurement module exposes joint-angle time series, bilateral absolute
angle differences, finite-difference angular velocity, and explicitly
delimited repetition summaries (duration, observed phase durations, and
observed range of motion). It does not assess form or provide coaching feedback.
The Streamlit upload flow now includes these measurements in JSONL schema v0.4
and displays summaries for algorithmically completed squat reps. Timestamps use
a constant-FPS frame timeline; variable-frame-rate video needs preprocessing.
These are descriptive measurements only, not validated form assessments.
See [the feature-engine protocol](docs/BIOMECHANICAL_FEATURES.md).


## Squat movement-quality validation framework

The first validation framework is intentionally a gate, not a form scorer.
Candidate indicators remain measurement-only until their rationale, annotation
protocol, participant-independent validation, expert review, and report are
complete. The gate can return only `cannot_assess` or
`eligible_for_human_review`; automated feedback and aggregate form scores
remain disabled. See [the validation framework](docs/SQUAT_MOVEMENT_QUALITY_VALIDATION.md)
and [the draft protocol](exercises/validation/squat_movement_quality_v0.1.json).

## Squat reference data collection

Before collecting reference videos, follow the [squat data collection and review protocol](docs/SQUAT_REFERENCE_DATA_COLLECTION.md). Use the neutral [per-repetition review template](data/annotations/squat_review_template.csv) for independent human review. The template records assessability and observable evidence only; it does not assign form-correctness labels. Keep identifiable videos, consent records, and identity keys outside this public repository.

## Annotation review quality control

Use the [two-reviewer annotation review QC guide](docs/ANNOTATION_REVIEW_QUALITY_CONTROL.md) and run `python scripts/audit_annotation_reviews.py --review-csv data/annotations/session_001_review.csv --output outputs/session_001_review_qc.json`. The audit checks workflow completeness only and never approves ground truth or movement quality.

## Reference dataset manager

Use `data/annotations/reference_dataset_manifest_template.csv` as the linked-session register. It connects prediction output, both independent reviewer timestamp files, the review summary and QC report, and the adjudicated ground-truth file.

```bash
python scripts/audit_reference_dataset.py --manifest data/annotations/reference_dataset_manifest.csv --output outputs/reference_dataset_audit.json
```

The manager checks file links, review workflow status, protocol/governance metadata, explicit data-owner approval references, and participant split leakage. `ready_for_evaluation` is administrative readiness only; the tool never approves ground truth or establishes scientific validity. See [the reference dataset manager guide](docs/REFERENCE_DATASET_MANAGER.md).
## Pose dataset ingestion and canonicalization

Validate and normalize frame-level pose JSONL into the provider-labelled `fait_pose_frame_v1` schema:

```bash
python scripts/ingest_pose_jsonl.py --input outputs/session.jsonl --output outputs/session.canonical.jsonl --session-id session_pseudo_001 --provider mediapipe_pose_landmarker --model-version exact-model-version --coordinate-space mediapipe_world --units meter --landmark-schema mediapipe_pose_33
```

All metadata arguments must describe the actual source. The ingestion layer preserves coordinate values, rejects malformed or non-monotonic frames, invalid confidence values, duplicate landmark names/IDs, and missing coordinate metadata. It does not convert units, infer topology, interpolate missing points, or certify biomechanical equivalence. See [the ingestion guide](docs/POSE_DATASET_INGESTION.md).
## Provider-specific pose adapters

FAIT now includes an explicit MediaPipe Pose 33 index-to-name adapter and a generic adapter for documented indexed skeletons:

```python
from src.ingestion.providers import mediapipe_pose_33_to_fait
adapted = mediapipe_pose_33_to_fait(world_landmarks, coordinate_space="mediapipe_world")
```

The adapter reports mapped, missing, and unused source landmarks and retains each source index. Missing points are not inferred. A target landmark name does not establish anatomical equivalence across providers; other provider mappings require a documented topology and validation against actual exports. See [provider adapter documentation](docs/POSE_PROVIDER_ADAPTERS.md).

## Temporal pose-stream quality audit

Run a read-only audit of canonical pose JSONL to inspect timestamp intervals,
frame-index gaps, pose availability, and optional landmark coverage:

```bash
python scripts/audit_pose_stream.py --input outputs/session.canonical.jsonl --output outputs/session.temporal_audit.json
```

Supply expected FPS, maximum timestamp gap, or expected landmark names only
when justified by source metadata or an explicit downstream requirement. The
audit does not infer confirmed dropped frames, assume constant FPS for
variable-frame-rate sources, interpolate, or certify exercise-specific
measurement validity. See [the temporal data-quality guide](docs/TEMPORAL_DATA_QUALITY.md).


The Streamlit video workflow also runs a session-level temporal quality audit
using named MediaPipe world landmarks. When the audit requests review, the UI
hides repetition counts, repetition summaries, and joint-angle displays for
that session while retaining the annotated video and raw landmark export. The
JSON quality report can be downloaded separately. This is a conservative
engineering gate, not a scientific validation result.


The in-app temporal quality gate also checks per-landmark visibility for all
eight squat kinematic landmarks. The current prototype requires a visibility
value of at least 0.5 for each required point; missing confidence values cause
review rather than being assumed reliable. Presence confidence can be audited
when explicitly configured.

Provider adapters also reject malformed non-finite coordinates and invalid
supplied confidence values instead of silently discarding them. The session
report exposes visibility coverage and low/missing confidence observations.


## Camera view and framing audit

The Streamlit prototype asks the operator to declare the recording view. The current squat prototype only accepts a declared side view for its initial capture protocol. This is not automatic camera-orientation recognition and does not establish that the camera is calibrated or that the view is biomechanically valid. A separate image-space framing audit checks whether the eight required shoulder, hip, knee, and ankle landmarks are visible, have sufficient visibility, and remain away from frame boundaries. Any unsupported view or framing issue sends the session to review. See [Camera View & Framing Audit](docs/CAMERA_VIEW_AND_FRAMING.md).


## Trainee feedback dashboard (v0.1)

The upload-analysis screen now presents experimental completed-rep count, source-video duration, current squat phase, per-rep duration, and average rep duration when the session quality gate passes. The annotated export overlays the count and phase only when the full session-level quality gate passes. A compact generated WAV cue sequence provides a high beep for a completed state-machine cycle and a different double beep for tracking interruptions. These sounds are post-analysis playback, not live workout cues. They do not indicate correct/incorrect form. See [Trainee Feedback Dashboard](docs/TRAINEE_FEEDBACK_DASHBOARD.md).

Corrective posture feedback and form verdicts remain disabled because the squat definition is draft and not scientifically validated. The current app is still upload-based; live webcam processing and real-time audio delivery are not implemented.


## Arabic-first trainee interface

The trainee-facing Streamlit UI is Arabic-only for visible labels and right-to-left layout. Exercise names, camera options, quality warnings, metrics, tables, and download actions are displayed in Arabic. The annotated MP4 uses Arabic status, rep-count, and movement-phase overlays through Pillow and an Arabic-capable system font. See [Arabic Interface Requirements](docs/ARABIC_INTERFACE.md).


## Unified session validation pipeline

The video workflow combines the temporal pose-stream audit and camera/framing audit into one conservative session decision. Experimental measurement displays are allowed only when both component checks explicitly pass. Unknown or review statuses fail closed. This is a data-quality gate only: it does not validate exercise form or replace the independent safety gate. The Arabic UI shows the combined status and issue explanations. See [Unified Session Validation](docs/UNIFIED_SESSION_VALIDATION.md).


## Live camera mode

Run `streamlit run app.py`, allow webcam access in your browser, and use the **Live Camera** section. The live prototype currently supports a declared side view for experimental squat repetition tracking. It processes frames locally when the Streamlit server is running on your own computer and does not record the live stream. See [the live camera guide](docs/LIVE_CAMERA_MODE.md) for setup and limitations.


## Automatic pose dataset export (initial foundation)

Uploaded-video analysis now preserves all 33 MediaPipe image landmarks and all available
33 MediaPipe world landmarks per detected frame. The UI can package the session as a
ZIP containing JSONL frame records, image-landmark CSV, world-landmark CSV, and
provenance/quality metadata. See [the dataset export and assessment boundary](docs/AUTOMATIC_POSE_DATASET.md).

**Important:** the automatic exercise-quality classifier is not trained or validated
yet. Until that release gate is met, FAIT returns `cannot_assess` and does not
invent correct/incorrect labels or feed its own predictions back as ground truth.


## Prepare human-reviewed squat form data

Use the draft [squat form annotation protocol](docs/SQUAT_FORM_ANNOTATION_PROTOCOL.md)
and the [review record template](data/annotations/squat_form_review_template.json).
Each repetition record needs two independent reviewers, adjudication, consent,
evidence timestamps, repetition start/end bounds, a pseudonymous participant ID,
and one participant-level split (`train`, `validation`, or `test`).

Prepare an eligible annotation index:

```bash
python scripts/prepare_squat_form_dataset.py --input data/private_annotations/squat_reviews.jsonl --output outputs/squat_train_index.jsonl --report outputs/squat_train_index_audit.json
```

Only records passing the metadata gate are exported. `cannot_assess` is excluded
from binary training, and any participant appearing in multiple splits blocks the
entire export. This command does not train a model or prove label correctness.
Keep source videos, consent records, identity keys, and private annotations in
restricted storage outside this public repository.


## Public squat dataset sources and reviewer roles

See the [public squat dataset source register](docs/PUBLIC_SQUAT_DATASET_SOURCE_REGISTER.md)
for the UI-PRMD PDDL-licensed pose dataset, its limitations, the restricted
Fitness-AQA access route, and the exclusion rationale for weak/synthetic labels.
The [reviewer qualification register template](data/annotations/reviewer_qualification_register_template.csv)
defines two independent reviewers and one adjudicator. Keep actual names,
credentials, and contact details in restricted project records, never in this repo.


## UI-PRMD Vicon ingestion and feature extraction

The first Vicon adapter supports paired UI-PRMD position and angle files for
Deep Squat recordings. It validates 117 finite values per frame, decodes the
39 marker XYZ triplets and 39 joint Euler Y-X-Z triplets, and checks paired
frame counts. See [Vicon ingestion](docs/UI_PRMD_VICON_INGESTION.md).

Extract frame-level features from one paired recording:

```bash
python -m src.ingestion.ui_prmd_features \
  --positions data/external/ui_prmd/m01_s01_e02_positions.txt \
  --angles data/external/ui_prmd/m01_s01_e02_angles.txt \
  --output-dir outputs/ui_prmd
```

The CSV contains source marker coordinates, nominal per-marker velocities,
source Euler components, and selected marker-to-marker distances. It does not
infer anatomical knee/hip angles, movement correctness, or training labels.
The first-frame velocity is initialized to zero. Keep participant-level splits
separate to prevent leakage. See [feature extraction details](docs/UI_PRMD_VICON_FEATURES.md).


## Build and train the UI-PRMD Vicon baseline locally

You do not need to upload the large dataset archives. Extract both archives
under `data/external/ui_prmd/` and retain their original directory names:

```text
data/external/ui_prmd/
├── segmented_movements/Vicon/
└── incorrect_segmented_movements/Vicon/
```

Build one sample per segmented recording:

```bash
python scripts/build_ui_prmd_vicon_dataset.py --root data/external/ui_prmd --output-dir outputs/ui_prmd_dataset
```

Train the exploratory participant-held-out baseline:

```bash
python scripts/train_ui_prmd_vicon_baseline.py --dataset outputs/ui_prmd_dataset/ui_prmd_vicon_recordings.csv --output-dir outputs/ui_prmd_model
```

The builder reports files it cannot pair or whose participant ID cannot be
inferred. The trainer refuses small or leakage-prone splits. Its target is
only the coarse source folder category, not a specific technique error or
clinical verdict. Read [the complete local workflow](docs/UI_PRMD_VICON_TRAINING_WORKFLOW.md)
before interpreting results.
