"""Train and evaluate a conservative participant-held-out UI-PRMD baseline."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score, classification_report, confusion_matrix, f1_score,
    precision_score, recall_score, roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline


def train_baseline(dataset_csv: Path, output_dir: Path, test_size: float = 0.25, seed: int = 42) -> dict:
    data = pd.read_csv(dataset_csv)
    required = {"participant_id", "label", "recording_id", "label_name", "source_file"}
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"dataset missing required columns: {sorted(missing)}")
    if data["participant_id"].isna().any() or data["label"].isna().any():
        raise ValueError("participant IDs and labels must be present")
    labels = sorted(data["label"].unique().tolist())
    if labels != [0, 1]:
        raise ValueError(f"both source classes are required; found labels {labels}")
    groups = data["participant_id"].astype(str)
    if groups.nunique() < 5:
        raise ValueError(
            f"Need at least 5 distinct participants for a minimally useful grouped holdout; "
            f"found {groups.nunique()}. Collect more subjects before training."
        )

    excluded = required
    feature_columns = [c for c in data.columns if c not in excluded]
    X = data[feature_columns].replace([np.inf, -np.inf], np.nan)
    y = data["label"].astype(int)

    splitter = GroupShuffleSplit(n_splits=30, test_size=test_size, random_state=seed)
    split = None
    for train_idx, test_idx in splitter.split(X, y, groups):
        if y.iloc[train_idx].nunique() == 2 and y.iloc[test_idx].nunique() == 2:
            split = (train_idx, test_idx)
            break
    if split is None:
        raise ValueError(
            "Could not create a participant-independent split containing both classes "
            "in train and test. More participants per source class are required."
        )
    train_idx, test_idx = split
    train_groups = set(groups.iloc[train_idx])
    test_groups = set(groups.iloc[test_idx])
    if train_groups & test_groups:
        raise RuntimeError("participant leakage detected")

    model = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("classifier", RandomForestClassifier(
            n_estimators=500,
            class_weight="balanced_subsample",
            min_samples_leaf=2,
            max_features="sqrt",
            random_state=seed,
            n_jobs=-1,
        )),
    ])
    dummy = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("classifier", DummyClassifier(strategy="most_frequent")),
    ])
    model.fit(X.iloc[train_idx], y.iloc[train_idx])
    dummy.fit(X.iloc[train_idx], y.iloc[train_idx])

    pred = model.predict(X.iloc[test_idx])
    probabilities = model.predict_proba(X.iloc[test_idx])[:, 1]
    dummy_pred = dummy.predict(X.iloc[test_idx])
    metrics = {
        "test_recordings": int(len(test_idx)),
        "test_participants": sorted(test_groups),
        "train_participants": sorted(train_groups),
        "participant_leakage": False,
        "accuracy": float(accuracy_score(y.iloc[test_idx], pred)),
        "macro_f1": float(f1_score(y.iloc[test_idx], pred, average="macro", zero_division=0)),
        "precision_macro": float(precision_score(y.iloc[test_idx], pred, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(y.iloc[test_idx], pred, average="macro", zero_division=0)),
        "confusion_matrix_labels_0_then_1": confusion_matrix(y.iloc[test_idx], pred, labels=[0, 1]).tolist(),
        "classification_report": classification_report(
            y.iloc[test_idx], pred, labels=[0, 1],
            target_names=["source_segmented", "source_incorrect"],
            output_dict=True, zero_division=0,
        ),
        "dummy_accuracy": float(accuracy_score(y.iloc[test_idx], dummy_pred)),
        "roc_auc": float(roc_auc_score(y.iloc[test_idx], probabilities)),
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "feature_columns": feature_columns}, output_dir / "ui_prmd_vicon_rf_baseline.joblib")
    report = {
        "task": "coarse UI-PRMD source-directory binary classification",
        "dataset_csv": str(dataset_csv),
        "recordings": int(len(data)),
        "participants": int(groups.nunique()),
        "features": len(feature_columns),
        "class_counts": {str(k): int(v) for k, v in y.value_counts().sort_index().items()},
        "metrics": metrics,
        "interpretation": (
            "Research baseline only. This predicts the source folder category, not a "
            "specific technique error, clinical risk, or universal correct/incorrect verdict. "
            "A single grouped holdout on a small dataset is not sufficient evidence for release."
        ),
        "release_status": "not_validated",
    }
    (output_dir / "ui_prmd_vicon_rf_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/ui_prmd_model"))
    parser.add_argument("--test-size", type=float, default=0.25)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(train_baseline(args.dataset, args.output_dir, args.test_size, args.seed), indent=2))


if __name__ == "__main__":
    main()
