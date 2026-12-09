"""Create a leakage-reduced CredData experiment without changing source data."""

import argparse
import json
import os
import unicodedata
from itertools import combinations
from collections import Counter

import pandas as pd

from src.build_features import build_split_rows

SPLITS = ("train", "val", "test")
REQUIRED_COLUMNS = {"text", "label", "repo", "split"}


def normalize_text(text):
    """Comparison key only; model input retains the original text."""
    normalized = unicodedata.normalize("NFKC", str(text))
    return normalized.replace("\r\n", "\n").replace("\r", "\n").strip()


def _split_stats(frame):
    result = {}
    for split in SPLITS:
        part = frame[frame["split"] == split]
        result[split] = {
            "rows": int(len(part)),
            "repositories": int(part["repo"].nunique()),
            "unique_normalized_texts": int(part["_normalized_text"].nunique()),
            "duplicate_rows": int(len(part) - part["_normalized_text"].nunique()),
            "duplicate_share": (
                float(1 - part["_normalized_text"].nunique() / len(part))
                if len(part) else 0.0
            ),
            "positive_rows": int(part["label"].sum()),
            "negative_rows": int((part["label"] == 0).sum()),
        }
    return result


def _text_overlaps(frame):
    result = {}
    for first, second in combinations(SPLITS, 2):
        a = frame[frame["split"] == first]
        b = frame[frame["split"] == second]
        labels_by_text = a.groupby("_normalized_text")["label"].agg(set)
        shared = b[b["_normalized_text"].isin(labels_by_text.index)]
        conflicting_rows = sum(
            int(label not in labels_by_text[text])
            for label, text in shared[["label", "_normalized_text"]].itertuples(
                index=False, name=None
            )
        )
        result[f"{first}->{second}"] = {
            "rows_in_second_with_text_in_first": int(len(shared)),
            "unique_shared_texts": int(shared["_normalized_text"].nunique()),
            "rows_with_conflicting_label": int(conflicting_rows),
        }
    return result


def clean_splits(frame):
    missing = REQUIRED_COLUMNS - set(frame.columns)
    if missing:
        raise ValueError(f"CredData input is missing required columns: {sorted(missing)}")
    if not set(frame["split"].astype(str)).issubset(SPLITS):
        raise ValueError("CredData contains an unknown split name.")

    source = frame.copy().reset_index(drop=True)
    source["label"] = source["label"].astype(int)
    if not source["label"].isin((0, 1)).all():
        raise ValueError("Labels must be binary values 0 or 1.")
    source["_normalized_text"] = source["text"].map(normalize_text)
    if source["_normalized_text"].eq("").any():
        raise ValueError("CredData contains empty normalized text.")

    original_repos = {
        split: set(source.loc[source["split"] == split, "repo"])
        for split in SPLITS
    }
    for first, second in combinations(SPLITS, 2):
        if original_repos[first] & original_repos[second]:
            raise ValueError(f"Repository overlap exists between {first} and {second}.")

    text_labels = source.groupby("_normalized_text")["label"].agg(set)
    conflict_texts = set(text_labels[text_labels.map(len) > 1].index)
    raw_stats = _split_stats(source)
    raw_overlaps = _text_overlaps(source)
    conflict_rows = source[source["_normalized_text"].isin(conflict_texts)]

    unambiguous = source[~source["_normalized_text"].isin(conflict_texts)].copy()
    original_split_texts = {
        split: set(unambiguous.loc[unambiguous["split"] == split, "_normalized_text"])
        for split in SPLITS
    }

    val_source = unambiguous[unambiguous["split"] == "val"]
    val = val_source.drop_duplicates("_normalized_text", keep="first").copy()
    val_texts = set(val["_normalized_text"])

    test_source = unambiguous[unambiguous["split"] == "test"]
    test_unique = test_source.drop_duplicates("_normalized_text", keep="first")
    test_without_train = test_unique[
        ~test_unique["_normalized_text"].isin(original_split_texts["train"])
    ]
    test = test_without_train[
        ~test_without_train["_normalized_text"].isin(val_texts)
    ].copy()

    train_source = unambiguous[unambiguous["split"] == "train"]
    heldout_texts = original_split_texts["val"] | original_split_texts["test"]
    train_without_heldout = train_source[
        ~train_source["_normalized_text"].isin(heldout_texts)
    ]
    train = train_without_heldout.drop_duplicates(
        "_normalized_text", keep="first"
    ).copy()

    cleaned_parts = {"train": train, "val": val, "test": test}
    for first, second in combinations(SPLITS, 2):
        first_texts = set(cleaned_parts[first]["_normalized_text"])
        second_texts = set(cleaned_parts[second]["_normalized_text"])
        if first_texts & second_texts:
            raise ValueError(f"Text overlap remains between {first} and {second}.")

    for split, part in cleaned_parts.items():
        if part.empty or part["label"].nunique() != 2:
            raise ValueError(f"Cleaned {split} split must contain both labels.")

    removed = {
        "conflicting_label_rows_by_split": {
            split: int((conflict_rows["split"] == split).sum())
            for split in SPLITS
        },
        "conflicting_unique_texts": int(len(conflict_texts)),
        "train_rows_removed_for_val_or_test_text_overlap": int(
            len(train_source) - len(train_without_heldout)
        ),
        "train_duplicate_rows_removed_within_split": int(
            len(train_without_heldout) - len(train)
        ),
        "val_duplicate_rows_removed_within_split": int(
            len(val_source) - len(val)
        ),
        "test_duplicate_rows_removed_within_split": int(
            len(test_source) - len(test_unique)
        ),
        "test_unique_rows_removed_for_original_train_overlap": int(
            len(test_unique) - len(test_without_train)
        ),
        "test_rows_removed_for_validation_overlap": int(
            len(test_without_train) - len(test)
        ),
    }

    cleaned = pd.concat(
        [cleaned_parts[split] for split in SPLITS], ignore_index=True
    ).drop(columns="_normalized_text")
    clean_stats_frame = cleaned.copy()
    clean_stats_frame["_normalized_text"] = clean_stats_frame["text"].map(
        normalize_text
    )
    audit = {
        "normalization": (
            "Unicode NFKC; chuẩn hóa CRLF/CR thành LF; bỏ khoảng trắng "
            "đầu/cuối; giữ nguyên hoa/thường và khoảng trắng bên trong. Chỉ "
            "dùng để so khớp; giữ nguyên văn bản gốc khi tạo feature."
        ),
        "raw": {
            "splits": raw_stats,
            "cross_split_text_overlap": raw_overlaps,
            "conflicting_unique_texts": int(len(conflict_texts)),
            "conflicting_rows": int(len(conflict_rows)),
        },
        "cleaning_policy": {
            "conflicting_texts": (
                "Remove every row for a normalized text having both labels; "
                "no content-only adjudication is possible."
            ),
            "within_split_duplicates": (
                "Keep the first row in source order for each normalized text."
            ),
            "train_overlap": (
                "Remove from train every text also present in original validation "
                "or test, after conflicting-label groups are removed."
            ),
            "test_overlap": (
                "Deduplicate test; remove text present in original train or "
                "clean validation so the evaluation subset has no text leakage."
            ),
        },
        "removed": removed,
        "clean": {
            "splits": _split_stats(clean_stats_frame),
            "cross_split_unique_text_overlap": {
                f"{first}-{second}": len(
                    set(cleaned_parts[first]["_normalized_text"])
                    & set(cleaned_parts[second]["_normalized_text"])
                )
                for first, second in combinations(SPLITS, 2)
            },
            "cross_split_repository_overlap": {
                f"{first}-{second}": len(
                    set(cleaned_parts[first]["repo"])
                    & set(cleaned_parts[second]["repo"])
                )
                for first, second in combinations(SPLITS, 2)
            },
        },
    }
    return cleaned, audit


def build_clean_features(cleaned, feature_dir):
    os.makedirs(feature_dir, exist_ok=True)
    feature_stats = {}
    for split in SPLITS:
        part = cleaned[cleaned["split"] == split].reset_index(drop=True)
        stats = Counter()
        features = build_split_rows(part, stats)
        features.to_csv(
            os.path.join(feature_dir, f"creddata_{split}.csv"), index=False
        )
        feature_stats[split] = {
            key: int(value) for key, value in stats.items()
        }
    return feature_stats


def main():
    parser = argparse.ArgumentParser(
        description="Build a leakage-reduced CredData training experiment."
    )
    parser.add_argument("--tag", default="creddata_dedup_v1")
    args = parser.parse_args()

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = os.path.join(base_dir, "data")
    source_path = os.path.join(data_dir, "external", "creddata.csv")
    experiment_dir = os.path.join(data_dir, "experiments", args.tag)
    report_path = os.path.join(
        base_dir, "reports", f"{args.tag}_data_audit.json"
    )
    if not os.path.isfile(source_path):
        raise FileNotFoundError(f"CredData input not found: {source_path}")
    if os.path.exists(experiment_dir) or os.path.exists(report_path):
        raise FileExistsError(
            f"Refusing to overwrite an existing experiment: {args.tag}"
        )

    raw = pd.read_csv(source_path, keep_default_na=False)
    cleaned, audit = clean_splits(raw)
    external_dir = os.path.join(experiment_dir, "external")
    os.makedirs(external_dir, exist_ok=False)
    cleaned.to_csv(
        os.path.join(external_dir, "creddata.csv"), index=False
    )
    audit["candidate_feature_build"] = build_clean_features(
        cleaned, os.path.join(experiment_dir, "features")
    )
    external_dir = os.path.join(data_dir, "external")
    audit["independent_holdout_check"] = {
        "status": "not_available",
        "local_external_csv_files": sorted(
            name for name in os.listdir(external_dir) if name.lower().endswith(".csv")
        ),
        "synthetic_data_present": all(
            os.path.isfile(os.path.join(data_dir, f"{split}.csv"))
            for split in SPLITS
        ),
        "repository_overlap_checked": False,
        "content_overlap_checked": False,
        "reason": (
            "No second labeled repository dataset was present; synthetic data "
            "is not a substitute for an independent real-world holdout."
        ),
    }

    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as report:
        json.dump(audit, report, ensure_ascii=False, indent=2)

    print(f"Clean dataset saved to data/experiments/{args.tag}/")
    print(f"Audit saved to reports/{args.tag}_data_audit.json")
    print(f"Conflicting texts excluded: {audit['raw']['conflicting_unique_texts']}")
    for split, stats in audit["clean"]["splits"].items():
        print(
            f"{split}: {stats['rows']} lines, {stats['repositories']} repos, "
            f"{stats['positive_rows']} positive"
        )


if __name__ == "__main__":
    main()
