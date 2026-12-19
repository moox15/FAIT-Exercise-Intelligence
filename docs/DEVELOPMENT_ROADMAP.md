# Development Roadmap

## Milestone 0 — Specification baseline
- [x] Create repository
- [x] Define system scope and principles
- [x] Document initial candidate datasets
- [x] Define initial schema and safety boundaries

**Exit criteria:** team agrees on the scope, data governance, and first prototype target.

## Milestone 1 — Pose estimation proof of concept
- [ ] Create reproducible Python environment
- [ ] Run MediaPipe Pose Landmarker on a local video/webcam
- [ ] Render landmarks and skeleton
- [ ] Export timestamped landmark JSONL
- [ ] Record latency and dropped frames

**Exit criteria:** stable pose output on a documented test set, with missing/low-confidence states handled.

## Milestone 2 — Kinematic utilities
- [x] Implement 3-point angle calculation (2D and 3D geometric inner angle)
- [x] Add unit tests for known geometric cases
- [x] Add optional landmark visibility/presence checks
- [x] Add coordinate-space metadata
- [ ] Execute the unit test suite in the target environment
- [x] Add MediaPipe 33-landmark name adapter and connect world landmarks to squat joint-angle features in Streamlit
- [ ] Execute adapter/feature unit tests in the target environment
- [ ] Compare image and world-coordinate feature behavior on recorded samples

**Exit criteria:** deterministic angle utilities with passing tests and documented behavior across supported coordinate spaces. Code and tests are committed; execution and camera-data validation remain pending. MediaPipe-to-world-landmark feature wiring is implemented but has not yet been run locally.

## Milestone 3 — First exercise definition
- [ ] Select one exercise with suitable data and clear camera view
- [x] Implement experimental temporal phase and complete-cycle rep state machine (configurable draft thresholds)
- [ ] Define required landmarks and features
- [ ] Create annotated sample sequences
- [x] Add synthetic unit tests for complete/partial reps, short cycles, invalid observations, timestamp errors, and long gaps
- [x] Add offline evaluator for event-level precision/recall/F1, count error, timing error, and valid-frame ratio
- [x] Add multi-session dataset evaluator with participant split leakage checks
- [ ] Validate phases and rep counts on annotated real videos including pauses, reversals, and occlusion

**Exit criteria:** reliable baseline rep tracking within a declared test scope. The current state machine is experimental; real-video validation remains pending.

## Milestone 4 — Dataset ingestion
- [ ] Review terms and licenses
- [ ] Build dataset register
- [x] Define a session manifest for prediction/annotation paths and participant-independent splits
- [ ] Write conversion scripts
- [ ] Verify skeleton mapping and units
- [ ] Split by participant/session

**Exit criteria:** reproducible ingestion with provenance and no license ambiguity.

## Milestone 5 — Movement-quality baseline
- [x] Define evidence-first indicator eligibility gate; automated feedback remains disabled
- [x] Document squat reference data collection and independent review protocol
- [x] Add a neutral two-reviewer per-repetition review template (no correctness labels)
- [x] Add annotation review QC audit for reviewer independence, disagreement, uncertainty, and adjudication completeness
- [ ] Pilot the recording and annotation workflow with consented participants
- [ ] Measure reviewer agreement and adjudicate disagreements
- [ ] Establish participant-independent splits and evaluate coverage
- [ ] Select one or two measurable form indicators
- [ ] Obtain expert review for criterion definitions
- [ ] Implement interpretable baseline rules
- [ ] Evaluate precision, recall, abstention, and subgroup behavior

**Exit criteria:** each output has evidence, limitations, and a validation report.

## Milestone 6 — Model experiments
- [ ] Establish feature-based baseline
- [ ] Compare candidate classifiers
- [ ] Evaluate temporal models only if justified
- [ ] Calibrate confidence
- [ ] Perform subject-independent evaluation

**Exit criteria:** documented comparison showing measurable benefit over baseline.

## Milestone 7 — FAIT integration
- [ ] Define typed API contract
- [ ] Add model/rule versioning
- [ ] Add structured logs and health checks
- [ ] Integrate with existing safety gate
- [ ] Run end-to-end regression tests

**Exit criteria:** integration cannot bypass safety controls and has a tested failure mode.

## Milestone 8 — Expand exercise coverage
Add new exercise families only when their definitions, required views, data sources, labels, tests, and acceptance criteria are ready.

### Reference dataset management (v0.1)
- [x] Add a linked-session manifest for predictions, independent reviewer labels, review summary/QC, and adjudicated labels
- [x] Validate linked files, session identity, review workflow, governance metadata, and participant-independent splits
- [x] Require a separate human data-owner approval reference; automated tools never approve ground truth
- [ ] Pilot the complete collection-to-evaluation workflow on consented, non-identifying reference sessions
- [ ] Run the full test suite and inspect generated reports in the target environment
### Pose dataset ingestion (v0.1)
- [x] Define provider-labelled canonical frame schema with explicit coordinate space and units
- [x] Add JSONL normalizer with finite-coordinate, confidence, duplicate-landmark, and monotonic-timestamp validation
- [x] Preserve coordinate values and record source/ingestion provenance without implicit transforms
- [ ] Add provider-specific adapters and verify topology/units against real source exports
- [ ] Run ingestion tests and round-trip checks in the target environment
### Provider-specific pose adapters (v0.1)
- [x] Add explicit MediaPipe Pose 33 index/name mapping
- [x] Add generic indexed-topology adapter with missing/unused landmark report
- [x] Preserve source indices through canonical record normalization
- [ ] Select and document a second provider's exact topology before adding its mapping
- [ ] Verify provider mappings and units against real source exports and execute tests

### Temporal data-quality audit (v0.1)
- [x] Report frame-index discontinuities and pose-missing frames without fabricating observations
- [x] Summarize timestamp intervals; keep expected-FPS checks explicitly optional
- [x] Add optional caller-defined maximum-gap and expected-landmark coverage checks
- [x] Add CLI, tests, and interpretation/safety documentation
- [ ] Execute temporal-audit tests and inspect reports on representative constant- and variable-frame-rate source exports

- [x] Integrate session temporal audit into Streamlit and suppress measurement displays when review is required
- [x] Export the session temporal quality report as JSON
- [ ] Validate the in-app gate on representative videos, including intermittent pose loss and variable-frame-rate sources

- [x] Add per-landmark visibility/presence quality checks with explicit thresholds and missing-confidence reporting
- [ ] Validate confidence behavior against MediaPipe outputs and representative videos

- [x] Reject malformed provider coordinates and out-of-range/non-finite visibility or presence values
- [x] Display visibility and optional presence diagnostics in the Streamlit session report


### Camera view and framing audit (v0.1)
- [x] Require an explicit operator-declared camera view in the video workflow
- [x] Add exercise-specific allowed-view check (side-view-only prototype for squat)
- [x] Audit required image-space landmarks, visibility, and frame-edge proximity
- [x] Gate measurement displays when camera/framing checks require review
- [x] Export camera audit details in the session quality JSON
- [ ] Verify the declared view against manually reviewed clips and camera setup metadata
- [ ] Validate framing limits and view requirements on consented reference videos
- [ ] Add calibrated camera geometry only if a validated measurement requires it


### Trainee feedback dashboard (v0.1)
- [x] Display experimental completed-rep count, video duration, phase, and rep duration summaries when session quality passes
- [x] Overlay experimental count and phase on the annotated export
- [x] Generate post-analysis confirmation and tracking-interruption audio cues
- [ ] Implement a streaming live-camera runtime and bounded-latency event delivery
- [ ] Validate rep counting on consented reference videos before enabling any form-quality labels
- [ ] Complete expert-reviewed indicator definitions and participant-independent validation before corrective voice coaching


### Arabic-first user interface
- [x] Set the trainee-facing Streamlit interface to Arabic with right-to-left layout
- [x] Translate exercise choices, camera choices, metrics, warnings, and download actions
- [x] Render Arabic status, rep-count, and movement-phase labels on annotated video using Pillow and Arabic-capable fonts
- [ ] Visually verify Arabic shaping and layout on the target Windows laptop and a Linux deployment


### Unified session validation pipeline (v0.1)
- [x] Combine temporal and camera/framing audit results into one conservative decision
- [x] Preserve issue provenance by component and fail closed on unknown statuses
- [x] Gate experimental measurement displays on both component audits
- [x] Keep form assessment disabled and preserve the independent safety boundary
- [x] Display combined status and issue explanations in Arabic
- [x] Run the new pipeline tests and full regression suite in CI (183 tests passed)
- [x] Add and pass a Python syntax compilation check for the application, source modules, and scripts
- [ ] Validate combined decisions against representative real videos and edge cases


### CI regression follow-up
- [x] Adjust state-machine test helper to capture one-frame events across repeated samples without changing production event semantics
- [x] Use a realistic non-zero sample gap for interval-phase reconstruction tests
- [x] Allow pending dataset-owner approval without an approval reference; require the reference only after approval
- [x] Correct test fixtures so governance violations are not overwritten by fixture setup
- [x] Treat adjudicated uncertainty as a completed review workflow while preserving the uncertainty record
- [x] Confirm the complete GitHub Actions suite passes after these corrections


**CI verification record (19 Dec 2026):** GitHub Actions run [50481821831](https://github.com/moox15/FAIT-Exercise-Intelligence/actions/runs/50481821831) completed successfully. Python syntax compilation passed and the full suite reported 183 passed. Real-video validation and visual inspection on the target Windows laptop remain outstanding.
