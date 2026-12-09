"""Validation-only ablation of Regex and entropy feature groups."""

import json
import os

import numpy as np
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold

from src.evaluate import binary_metrics, regex_entropy_predictions, regex_predictions
from src.feature_extractor import META_COLUMNS
from src.scoring import score_lines
from src.train_ml import build_base_models

THRESHOLDS = (0.5, 0.8)
BOOTSTRAP_REPEATS = 1000
SEED = 42


def _feature_columns(frame):
    return [column for column in frame.columns if column not in META_COLUMNS]


def _line_metrics(y_true, scores):
    result = {
        "roc_auc": float(roc_auc_score(y_true, scores)),
        "pr_auc": float(average_precision_score(y_true, scores)),
        "thresholds": {},
    }
    for threshold in THRESHOLDS:
        metrics = binary_metrics(y_true, scores >= threshold)
        result["thresholds"][str(threshold)] = metrics
    return result


def _bootstrap_f1_delta(y_true, predictions, groups, repeats=BOOTSTRAP_REPEATS):
    rng = np.random.default_rng(SEED)
    unique_groups = np.unique(groups)
    indices = {group: np.flatnonzero(groups == group) for group in unique_groups}
    deltas = {str(t): [] for t in THRESHOLDS}

    for _ in range(repeats):
        chosen = rng.choice(unique_groups, size=len(unique_groups), replace=True)
        sample = np.concatenate([indices[group] for group in chosen])
        for threshold in THRESHOLDS:
            key = str(threshold)
            full = binary_metrics(y_true[sample], predictions["full"][sample] >= threshold)
            for name in predictions:
                if name == "full":
                    continue
                ablated = binary_metrics(y_true[sample], predictions[name][sample] >= threshold)
                deltas[key].append((name, full["f1"] - ablated["f1"]))

    intervals = {}
    for threshold, values in deltas.items():
        by_name = {}
        for name in predictions:
            if name == "full":
                continue
            samples = [delta for model_name, delta in values if model_name == name]
            by_name[name] = [
                float(np.percentile(samples, 2.5)),
                float(np.percentile(samples, 97.5)),
            ]
        intervals[threshold] = by_name
    return intervals


def run():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    report_dir = os.path.join(base_dir, "reports")

    train = pd.read_csv(os.path.join(data_dir, "features", "creddata_train.csv"))
    source_val = pd.read_csv(
        os.path.join(data_dir, "external", "creddata.csv"), keep_default_na=False
    )
    source_val = source_val[source_val["split"] == "val"].reset_index(drop=True)

    if len(source_val) == 0 or source_val["label"].nunique() != 2:
        raise ValueError("CredData validation must contain positive and negative lines.")
    val_train_features = pd.read_csv(
        os.path.join(data_dir, "features", "creddata_val.csv")
    )
    if len(val_train_features) == 0 or val_train_features["label"].nunique() != 2:
        raise ValueError("CredData validation features must contain both candidate labels.")

    all_columns = _feature_columns(train)
    regex_columns = [
        column for column in all_columns
        if column.startswith("regex_type_") or column == "source_regex"
    ]
    if "entropy" not in all_columns or not regex_columns:
        raise ValueError("Expected entropy and Regex metadata features were not found.")

    variants = {
        "full": [],
        "without_entropy": ["entropy"],
        "without_regex_metadata": regex_columns,
        "without_entropy_and_regex_metadata": ["entropy", *regex_columns],
    }
    y_train = train["label"].astype(int)
    groups = train["_repo"].astype(str).to_numpy()
    splits = list(GroupKFold(n_splits=5).split(train, y_train, groups))
    y_lines = source_val["label"].astype(int).to_numpy()
    line_groups = source_val["repo"].astype(str).to_numpy()
    texts = source_val["text"].astype(str).tolist()
    paths = source_val["file_path"].astype(str).tolist()
    line_scores = {}
    candidate_count = 0
    candidate_presence = None

    for name, removed in variants.items():
        columns = [column for column in all_columns if column not in removed]
        x_train = train.reindex(columns=columns)
        estimator = build_base_models(y_train)["XGBoost"]
        model = CalibratedClassifierCV(estimator, method="isotonic", cv=splits)
        model.fit(x_train, y_train)

        scored_lines = score_lines(zip(texts, paths), model, columns)
        if name == "full":
            candidate_count = sum(line.n_candidates for line in scored_lines)
            candidate_presence = np.asarray(
                [line.n_candidates > 0 for line in scored_lines], dtype=float
            )
        line_scores[name] = np.asarray([line.score for line in scored_lines])

    baselines = {
        "regex": regex_predictions(source_val["text"].astype(str)),
        "regex_entropy": regex_entropy_predictions(source_val["text"].astype(str)),
        "candidate_only": candidate_presence,
    }

    results = {
        "protocol": {
            "dataset": "CredData validation only",
            "n_lines": int(len(source_val)),
            "n_repositories": int(source_val["repo"].nunique()),
            "n_secret_lines": int(y_lines.sum()),
            "candidate_count": int(candidate_count),
            "training_candidates": int(len(train)),
            "thresholds": list(THRESHOLDS),
            "bootstrap_repeats": BOOTSTRAP_REPEATS,
            "seed": SEED,
            "model": "XGBoost + isotonic; fixed from creddata_candidate_v3",
            "candidate_generation": "Same candidate extractor in every ML variant",
            "regex_metadata_features_removed": regex_columns,
        },
        "models": {},
    }

    for name, scores in line_scores.items():
        result = _line_metrics(y_lines, scores)
        result["feature_count"] = len(all_columns) - len(variants[name])
        results["models"][name] = result
    for name, predictions in baselines.items():
        results["models"][name] = binary_metrics(y_lines, predictions)

    comparisons = dict(line_scores)
    comparisons.update(baselines)
    results["f1_delta_bootstrap_ci"] = _bootstrap_f1_delta(
        y_lines, comparisons, line_groups
    )

    os.makedirs(report_dir, exist_ok=True)
    output_json = os.path.join(report_dir, "feature_ablation_validation.json")
    with open(output_json, "w", encoding="utf-8") as file:
        json.dump(results, file, ensure_ascii=False, indent=2)

    print(f"Saved validation-only ablation results: {output_json}")
    print(f"CredData validation: {len(source_val)} lines, {candidate_count} candidates")
    for name, metrics in results["models"].items():
        print(f"\n{name}")
        if "thresholds" in metrics:
            for threshold, values in metrics["thresholds"].items():
                print(
                    f"  threshold={threshold}: precision={values['precision']:.4f}, "
                    f"recall={values['recall']:.4f}, f1={values['f1']:.4f}, "
                    f"fpr={values['fpr']:.4f}"
                )
            print(
                f"  ROC-AUC={metrics['roc_auc']:.4f}, "
                f"PR-AUC={metrics['pr_auc']:.4f}"
            )
        else:
            print(
                f"  precision={metrics['precision']:.4f}, recall={metrics['recall']:.4f}, "
                f"f1={metrics['f1']:.4f}, fpr={metrics['fpr']:.4f}"
            )
    print("\nPaired repo-bootstrap 95% CI for F1(full) - F1(ablation):")
    for threshold, models in results["f1_delta_bootstrap_ci"].items():
        print(f"  threshold={threshold}: {models}")


if __name__ == "__main__":
    run()
