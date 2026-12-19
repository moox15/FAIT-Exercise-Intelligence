# UI-PRMD Vicon dataset build and baseline training

This workflow runs locally on the user's machine so the full dataset archives do
not need to be uploaded to GitHub or ChatGPT.

## 1. Extract both archives

Keep the original folder names, ideally in this layout:

```text
data/external/ui_prmd/
├── segmented_movements/
│   └── Vicon/
└── incorrect_segmented_movements/
    └── Vicon/
```

The builder recursively searches for paired `*_positions.txt` and
`*_angles.txt` files, excludes Kinect paths, and infers the coarse source
class from the containing directory. It extracts a participant token such as
`s01` from the recording path. If it cannot infer the participant unambiguously,
it skips that recording and reports the reason.

## 2. Build one row per recording

From the repository root:

```bash
python scripts/build_ui_prmd_vicon_dataset.py ^
  --root data/external/ui_prmd ^
  --output-dir outputs/ui_prmd_dataset
```

Outputs:
- `ui_prmd_vicon_recordings.csv`: one aggregate feature vector per recording;
- `ui_prmd_vicon_dataset_audit.json`: counts, participant coverage, and skipped files.

Frame-level features are summarized per recording (mean, standard deviation,
minimum, maximum, median, 10th/90th percentiles, range, and first-to-last delta).
Frames are not treated as independent samples.

## 3. Train a research baseline

```bash
python scripts/train_ui_prmd_vicon_baseline.py ^
  --dataset outputs/ui_prmd_dataset/ui_prmd_vicon_recordings.csv ^
  --output-dir outputs/ui_prmd_model
```

The script uses a participant-grouped holdout, checks that both classes occur
in train and test, compares a Random Forest with a majority-class baseline,
and writes a serialized model and metrics report. It refuses to train when
fewer than five distinct participants are available or a leakage-safe split
cannot be formed.

## Interpretation and release boundary

The labels are only the coarse source-directory classes (segmented vs incorrect
segmented). They are not expert-verified, fine-grained error labels and do not
support medical or universal technique verdicts. A baseline score is exploratory;
release requires independent expert annotation, participant-independent
multi-fold evaluation, uncertainty/abstention tests, and a versioned validation
report. Never upload participant-identifiable data to the public repository.
