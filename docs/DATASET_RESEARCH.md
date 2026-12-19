# Dataset Research

**Status:** Initial candidate list. Verify access terms and license before downloading, using, or redistributing any data.

## 1. Research principles

No single public dataset should be assumed to cover all gym, cardio, yoga, Pilates, sports, and rehabilitation exercises. Different datasets use different sensors, skeleton definitions, coordinate frames, populations, and annotation protocols.

For each candidate, record:
- Official source and paper
- License and terms of use
- Whether commercial use is allowed
- Redistribution restrictions
- Raw modalities (RGB, depth, skeleton, motion capture)
- Skeleton topology and coordinate units
- Exercise classes and number of participants
- Correct/incorrect labels and how they were assigned
- Expert or clinical scoring
- Demographic and camera/view coverage
- Train/test split recommendations

## 2. Candidate datasets

### UI-PRMD
- Focus: physical rehabilitation movements.
- The dataset description reports 10 healthy subjects performing 10 repetitions of 10 rehabilitation movements.
- Data were captured using Vicon optical motion capture and Microsoft Kinect.
- Includes joint positions/angles and examples of correct and intentionally incorrect/suboptimal movements.
- Usefulness: useful for studying structured movement representation and selected form deviations.
- Limitations: small participant count and rehabilitation-specific exercise scope; not a general gym dataset.
- Paper: https://www.mdpi.com/2306-5729/3/1/2
- Dataset record: https://zenodo.org/records/23104965

### KIMORE
- Focus: movement assessment for physical rehabilitation.
- The paper describes five rehabilitation exercises, RGB/depth video, skeleton joint positions, physician-defined features, and clinician assessment.
- Usefulness: useful for exploring feature-based movement scoring and comparison with clinician assessments.
- Limitations: narrow clinical exercise scope; sensor/feature conventions may differ from MediaPipe.
- PubMed: https://pubmed.ncbi.nlm.nih.gov/31217121/
- IEEE: https://ieeexplore.ieee.org/document/8736767

## 3. Compatibility warning

Do not directly concatenate skeleton coordinates from different sources. First map joint definitions, coordinate frames, units, handedness, timestamps, and missing-joint conventions. Keep the original data and a reproducible conversion script.

## 4. Dataset register template

| Field | Required value |
|---|---|
| dataset_id | Stable internal ID |
| title | Official dataset name |
| source_url | Official download or record |
| paper_url | Publication |
| version | Dataset version |
| license | Exact license or terms |
| commercial_use | Allowed / prohibited / unclear |
| redistribution | Allowed / prohibited / unclear |
| modalities | RGB, depth, skeleton, mocap |
| skeleton_format | Joint names and topology |
| participants | Verified count |
| classes | Verified exercise labels |
| annotations | Verified labels and protocol |
| known_biases | Documented limitations |
| ingestion_status | Not reviewed / approved / rejected |

## 5. Rules before use

1. Read the dataset terms, not just the paper abstract.
2. Do not commit raw datasets or participant videos to this repository.
3. Store only metadata and scripts unless redistribution is explicitly permitted.
4. Preserve source attribution.
5. Keep subject identities separated across train/validation/test.
6. Record all preprocessing and conversion steps.
7. Do not assume a dataset's "correct" label is a medical safety judgment.

## 6. Expansion research

Future research should seek datasets covering resistance training, bodyweight exercise, yoga, Pilates, running, jumping, and sport-specific movement. Add a candidate only after locating a primary paper or official dataset record and documenting its actual contents. Avoid unverified counts and marketing claims.
