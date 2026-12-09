"""Compare the existing and leakage-reduced models on deduplicated CredData."""

import argparse
import datetime
import json
import os

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

from src.clean_creddata import SPLITS, normalize_text
from src.scoring import load_model, score_lines

DEFAULT_MODELS = ("creddata_candidate_v3", "creddata_dedup_v1")
FIXED_THRESHOLDS = (0.5, 0.8)
BOOTSTRAP_REPEATS = 1000
SEED = 42


def binary_metrics(labels, scores, threshold):
    predicted = scores >= threshold
    positive = labels == 1
    negative = ~positive
    true_positive = int(np.sum(predicted & positive))
    false_positive = int(np.sum(predicted & negative))
    false_negative = int(np.sum(~predicted & positive))
    true_negative = int(np.sum(~predicted & negative))
    precision = (
        true_positive / (true_positive + false_positive)
        if true_positive + false_positive else 0.0
    )
    recall = (
        true_positive / (true_positive + false_negative)
        if true_positive + false_negative else 0.0
    )
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0.0
    )
    fpr = (
        false_positive / (false_positive + true_negative)
        if false_positive + true_negative else 0.0
    )
    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "fpr": float(fpr),
        "pr_auc": float(average_precision_score(labels, scores)),
        "tp": true_positive,
        "fp": false_positive,
        "fn": false_negative,
        "tn": true_negative,
    }


def choose_f1_threshold(labels, scores):
    candidates = np.unique(scores)
    candidates = np.append(candidates, np.nextafter(float(scores.max()), np.inf))
    values = [
        (binary_metrics(labels, scores, float(threshold))["f1"], float(threshold))
        for threshold in candidates
    ]
    return max(values, key=lambda item: (item[0], item[1]))[1]


def repository_bootstrap(labels, scores, groups, threshold, repeats=BOOTSTRAP_REPEATS):
    rng = np.random.default_rng(SEED)
    unique_groups = np.unique(groups)
    indices = {group: np.flatnonzero(groups == group) for group in unique_groups}
    samples = {name: [] for name in ("precision", "recall", "f1", "fpr", "pr_auc")}
    valid_replicates = 0

    for _ in range(repeats):
        chosen = rng.choice(unique_groups, size=len(unique_groups), replace=True)
        sample_indices = np.concatenate([indices[group] for group in chosen])
        sampled_labels = labels[sample_indices]
        if np.unique(sampled_labels).size != 2:
            continue
        metrics = binary_metrics(
            sampled_labels, scores[sample_indices], threshold
        )
        valid_replicates += 1
        for name in samples:
            samples[name].append(metrics[name])

    if valid_replicates < int(repeats * 0.95):
        raise ValueError(
            f"Only {valid_replicates}/{repeats} valid repository bootstrap samples."
        )
    return {
        name: [
            float(np.percentile(values, 2.5)),
            float(np.percentile(values, 97.5)),
        ]
        for name, values in samples.items()
    } | {"valid_replicates": valid_replicates}


def score_dataset(frame, model, columns):
    line_scores = score_lines(
        zip(frame["text"].astype(str), frame["file_path"].astype(str)),
        model,
        columns,
    )
    return np.asarray([result.score for result in line_scores], dtype=float)


def evaluate_split(frame, scores, threshold, repeats):
    labels = frame["label"].astype(int).to_numpy()
    groups = frame["repo"].astype(str).to_numpy()
    return {
        "rows": int(len(frame)),
        "repositories": int(frame["repo"].nunique()),
        "prevalence": float(labels.mean()),
        "threshold": float(threshold),
        "metrics": binary_metrics(labels, scores, threshold),
        "repository_bootstrap_95ci": repository_bootstrap(
            labels, scores, groups, threshold, repeats
        ),
    }


def paired_repository_bootstrap_delta(
    frame, before_scores, after_scores, threshold, repeats=BOOTSTRAP_REPEATS
):
    labels = frame["label"].astype(int).to_numpy()
    before_point = binary_metrics(labels, before_scores, threshold)
    after_point = binary_metrics(labels, after_scores, threshold)
    groups = frame["repo"].astype(str).to_numpy()
    unique_groups = np.unique(groups)
    indices = {group: np.flatnonzero(groups == group) for group in unique_groups}
    rng = np.random.default_rng(SEED)
    deltas = {
        name: []
        for name in ("precision", "recall", "f1", "fpr", "pr_auc")
    }
    valid_replicates = 0

    for _ in range(repeats):
        chosen = rng.choice(unique_groups, size=len(unique_groups), replace=True)
        sample_indices = np.concatenate([indices[group] for group in chosen])
        sampled_labels = labels[sample_indices]
        if np.unique(sampled_labels).size != 2:
            continue
        before = binary_metrics(
            sampled_labels, before_scores[sample_indices], threshold
        )
        after = binary_metrics(
            sampled_labels, after_scores[sample_indices], threshold
        )
        valid_replicates += 1
        for name in deltas:
            deltas[name].append(after[name] - before[name])

    if valid_replicates < int(repeats * 0.95):
        raise ValueError(
            f"Only {valid_replicates}/{repeats} valid paired bootstrap samples."
        )
    return {
        name: {
            "delta": float(after_point[name] - before_point[name]),
            "ci_95": [
                float(np.percentile(values, 2.5)),
                float(np.percentile(values, 97.5)),
            ],
        }
        for name, values in deltas.items()
    } | {"valid_replicates": valid_replicates}


def _percent(value):
    return f"{100 * value:.2f}%"


def _interval(interval):
    return f"[{_percent(interval[0])}; {_percent(interval[1])}]"


def _metric_row(split_name, model_name, threshold_name, result):
    metrics = result["metrics"]
    intervals = result["repository_bootstrap_95ci"]
    return (
        f"| {split_name} | `{model_name}` | {threshold_name} "
        f"({result['threshold']:.4f}) | {_percent(metrics['precision'])} "
        f"{_interval(intervals['precision'])} | {_percent(metrics['recall'])} "
        f"{_interval(intervals['recall'])} | {_percent(metrics['f1'])} "
        f"{_interval(intervals['f1'])} | {_percent(metrics['fpr'])} "
        f"{_interval(intervals['fpr'])} | {_percent(metrics['pr_auc'])} "
        f"{_interval(intervals['pr_auc'])} |"
    )


def write_report(path, audit, results, model_tags):
    raw = audit["raw"]
    clean = audit["clean"]
    removed = audit["removed"]
    training = audit["training_details"]
    threshold = results["threshold_selection"]["threshold"]
    lines = [
        "# Rà soát rò rỉ dữ liệu và đánh giá sau khử trùng lặp",
        "",
        "## Quy tắc chuẩn hóa và rà soát",
        "",
        audit["normalization"],
        "",
        "So khớp nội dung dùng khóa chuẩn hóa; văn bản gốc được giữ làm đầu vào "
        "mô hình. Mọi nhóm văn bản xuất hiện với cả nhãn 0 và 1 được xem là chưa "
        "thể phân xử tự động và loại toàn bộ khỏi cả ba tập, không tự gán lại nhãn.",
        "",
        "| Tập gốc | Số dòng | Văn bản duy nhất | Dòng trùng nội bộ | Tỷ lệ trùng | Repo |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for split in SPLITS:
        stats = raw["splits"][split]
        lines.append(
            f"| {split} | {stats['rows']} | {stats['unique_normalized_texts']} "
            f"| {stats['duplicate_rows']} | {_percent(stats['duplicate_share'])} "
            f"| {stats['repositories']} |"
        )

    lines.extend([
        "",
        "### Trùng chéo và nhãn mâu thuẫn",
        "",
        "| Cặp tập | Dòng ở tập sau trùng tập trước | Văn bản duy nhất trùng | Dòng cùng văn bản khác nhãn |",
        "| --- | ---: | ---: | ---: |",
    ])
    for pair, stats in raw["cross_split_text_overlap"].items():
        lines.append(
            f"| {pair} | {stats['rows_in_second_with_text_in_first']} "
            f"| {stats['unique_shared_texts']} "
            f"| {stats['rows_with_conflicting_label']} |"
        )
    lines.extend([
        "",
        f"Có **{raw['conflicting_unique_texts']} văn bản** xuất hiện với cả hai "
        f"nhãn, tổng cộng **{raw['conflicting_rows']} dòng**. Do nội dung giống "
        "nhau không đủ để xác định nhãn đúng trong ngữ cảnh từng repository, "
        "toàn bộ các nhóm này bị loại.",
        "",
        "### Tập sạch được tạo",
        "",
        "Quy trình ưu tiên giữ validation; loại khỏi train mọi văn bản xuất hiện "
        "ở validation/test gốc; loại khỏi test văn bản đã xuất hiện trong train "
        "gốc hoặc validation; và chỉ giữ một dòng cho mỗi văn bản trong từng tập. "
        "Do đó các tập sạch không còn trùng văn bản hoặc repository "
        "(giao nội dung/repo cho mọi cặp tập đều bằng 0).",
        "",
        f"- Loại khỏi train do trùng validation/test: "
        f"{removed['train_rows_removed_for_val_or_test_text_overlap']} dòng.",
        f"- Loại khỏi test do trùng train gốc: "
        f"{removed['test_unique_rows_removed_for_original_train_overlap']} văn bản.",
        f"- Loại khỏi test do trùng validation: "
        f"{removed['test_rows_removed_for_validation_overlap']} văn bản.",
        f"- Loại trùng nội bộ sau khi xử lý nhóm mâu thuẫn: train "
        f"{removed['train_duplicate_rows_removed_within_split']}, validation "
        f"{removed['val_duplicate_rows_removed_within_split']}, test "
        f"{removed['test_duplicate_rows_removed_within_split']} dòng.",
        "",
        "| Tập sạch | Dòng | Repo | Secret | Không secret |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for split in SPLITS:
        stats = clean["splits"][split]
        lines.append(
            f"| {split} | {stats['rows']} | {stats['repositories']} "
            f"| {stats['positive_rows']} | {stats['negative_rows']} |"
        )

    lines.extend([
        "",
        "## Huấn luyện và đánh giá",
        "",
        f"Mô hình đối chứng là `{model_tags[0]}` đã huấn luyện trên dữ liệu "
        f"chưa khử trùng lặp; mô hình mới `{model_tags[1]}` được huấn luyện lại "
        "trên feature của train sạch bằng cùng luồng cấu hình `train_ml.py`. "
        "Không thay model production. Ngưỡng tối đa F1 được chọn trên validation "
        f"sạch bằng mô hình mới ({threshold:.4f}), rồi dùng chung cho cả hai "
        "mô hình trước khi tính kết quả test. Hai ngưỡng 0,5 và 0,8 được báo "
        "cáo riêng như phân tích độ nhạy.",
        "",
        "Khoảng tin cậy 95% dùng bootstrap theo repository (1.000 lần, seed 42). "
        "Kết quả test chỉ là **phân tích độ nhạy thăm dò**: test CredData đã được "
        "xem trong các phân tích trước, nên không phải holdout độc lập.",
        "",
        f"Model mới được chọn là `{training['selected_model']}` theo log-loss "
        f"validation {training['validation_log_loss']:.4f}, với "
        f"{training['n_train_candidates']} candidate train từ "
        f"{training['n_train_repositories']} repo và {training['n_features']} feature. "
        "Calibration dùng GroupKFold 5 fold theo repository.",
        "",
        "| Tập | Mô hình | Ngưỡng / cách đặt | Precision (CI) | Recall (CI) | F1 (CI) | FPR (CI) | PR-AUC (CI) |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ])
    for tag in model_tags:
        model_results = results[tag]
        for split_name in ("validation", "test"):
            selected = model_results[split_name]["metrics_at_selected_threshold"]
            lines.append(
                _metric_row(
                    split_name, tag, "ngưỡng chọn trên val", selected
                )
            )
        for fixed_threshold in FIXED_THRESHOLDS:
            key = str(fixed_threshold)
            lines.append(
                _metric_row(
                    "test", tag, f"cố định {fixed_threshold:.1f}",
                    model_results["test"]["fixed"][key],
                )
            )
    delta = results["paired_test_delta_at_selected_threshold"]
    lines.extend([
        "",
        f"Chênh lệch ghép cặp trên test sạch (mô hình mới trừ `{model_tags[0]}`), "
        f"cùng ngưỡng validation **{threshold:.4f}**:",
        "",
        "| Chỉ số | Chênh lệch (điểm %) | CI 95% bootstrap theo repository |",
        "| --- | ---: | ---: |",
    ])
    for metric in ("precision", "recall", "f1", "fpr", "pr_auc"):
        interval = delta[metric]["ci_95"]
        lines.append(
            f"| {metric} | {_percent(delta[metric]['delta'])} "
            f"| [{_percent(interval[0])}; {_percent(interval[1])}] |"
        )
    lines.extend([
        "",
        "PR-AUC được tính từ điểm liên tục; các chỉ số còn lại tính tại ngưỡng "
        "ghi trong bảng. CI là percentile theo các lần lấy mẫu repository có "
        "đủ cả hai nhãn. CI trên validation là có điều kiện theo ngưỡng đã chọn "
        "và không hiệu chỉnh cho việc tìm ngưỡng. Tập test giảm từ 7.438 xuống "
        "4.406 dòng sau khi loại trùng/mâu thuẫn và mọi nội dung trùng train/val; "
        "không so sánh trực tiếp các chỉ số test con này với kết quả trên toàn bộ "
        "test. Kết quả baseline trên test sạch vẫn cần diễn giải thận trọng vì "
        "model baseline từng được train trên dữ liệu có trùng lặp; đây không "
        "phải phép xác nhận độc lập.",
        "",
        "## Bộ dữ liệu độc lập",
        "",
        "Trong thư mục dữ liệu cục bộ hiện chỉ có CredData và dữ liệu tổng hợp "
        "tự sinh; chưa có bộ dữ liệu độc lập có nhãn và repository nguồn riêng "
        "để kiểm tra overlap với CredData. Vì vậy bước xác nhận tổng quát hóa "
        "độc lập **chưa thực hiện**. Không dùng dữ liệu tổng hợp thay cho holdout "
        "thực tế và không đưa ra kết luận tổng quát hóa từ kết quả test thăm dò.",
        "",
        "Model mới được lưu riêng trong `models/experiments/creddata_dedup_v1/` "
        "và chưa promote. Tạm chốt ngưỡng F1 tối đa 0,3118 **chỉ cho thí nghiệm**; "
        "chưa đưa vào production khi chưa có holdout độc lập. Dữ liệu sạch nằm "
        "dưới `data/experiments/` (đã bị gitignore); báo cáo số liệu không chứa "
        "văn bản dòng hay giá trị secret.",
        "",
        "### Lệnh tái lập",
        "",
        "```powershell",
        "python -m src.clean_creddata --tag creddata_dedup_v1",
        "python -m src.train_ml --train-on creddata --tag creddata_dedup_v1 --data-dir data/experiments/creddata_dedup_v1",
        "python -m src.evaluate_dedup_experiment --models creddata_candidate_v3 creddata_dedup_v1 --bootstrap 1000",
        "```",
        "",
    ])
    with open(path, "w", encoding="utf-8") as report:
        report.write("\n".join(lines))


def run_evaluation(data_dir, model_tags, output_dir, repeats):
    if len(model_tags) != 2 or model_tags[1] != "creddata_dedup_v1":
        raise ValueError(
            "Pass the existing baseline first and creddata_dedup_v1 second."
        )
    dataset_path = os.path.join(data_dir, "external", "creddata.csv")
    if not os.path.isfile(dataset_path):
        raise FileNotFoundError(f"Clean CredData not found: {dataset_path}")
    frame = pd.read_csv(dataset_path, keep_default_na=False)
    frame["_normalized_text"] = frame["text"].map(normalize_text)
    for split in SPLITS:
        part = frame[frame["split"] == split]
        if part["_normalized_text"].duplicated().any():
            raise ValueError(f"Clean {split} still contains duplicate text.")
    for first_index, first in enumerate(SPLITS):
        first_part = frame[frame["split"] == first]
        first_texts = set(first_part["_normalized_text"])
        first_repos = set(first_part["repo"])
        for second in SPLITS[first_index + 1:]:
            second_part = frame[frame["split"] == second]
            if first_texts & set(second_part["_normalized_text"]):
                raise ValueError(f"Clean text overlap remains: {first} and {second}.")
            if first_repos & set(second_part["repo"]):
                raise ValueError(
                    f"Clean repository overlap remains: {first} and {second}."
                )
    frame = frame.drop(columns="_normalized_text")
    datasets = {
        split: frame[frame["split"] == split].reset_index(drop=True)
        for split in ("val", "test")
    }
    for split, part in datasets.items():
        if part.empty or part["label"].nunique() != 2:
            raise ValueError(f"Clean {split} must contain both labels.")

    output_path = os.path.join(output_dir, "creddata_dedup_v1_metrics.json")
    report_path = os.path.join(output_dir, "creddata_dedup_v1.md")
    access_path = os.path.join(output_dir, "creddata_dedup_v1_test_access_log.txt")
    if any(os.path.exists(path) for path in (output_path, report_path, access_path)):
        raise FileExistsError("Refusing to overwrite a deduplication report.")

    scores_by_model = {}
    for tag in model_tags:
        model, columns = load_model(tag)
        scores_by_model[tag] = {
            split: score_dataset(datasets[split], model, columns)
            for split in ("val", "test")
        }

    selection_tag = model_tags[-1]
    val_labels = datasets["val"]["label"].astype(int).to_numpy()
    selected_threshold = choose_f1_threshold(
        val_labels, scores_by_model[selection_tag]["val"]
    )
    all_results = {}
    for tag in model_tags:
        val_scores = scores_by_model[tag]["val"]
        test_scores = scores_by_model[tag]["test"]
        validation_selected = evaluate_split(
            datasets["val"], val_scores, selected_threshold, repeats
        )
        test_selected = evaluate_split(
            datasets["test"], test_scores, selected_threshold, repeats
        )
        fixed_test = {
            str(threshold): evaluate_split(
                datasets["test"], test_scores, threshold, repeats
            )
            for threshold in FIXED_THRESHOLDS
        }
        all_results[tag] = {
            "validation": {
                "selected_threshold": float(selected_threshold),
                "metrics_at_selected_threshold": validation_selected,
            },
            "test": {
                "selected_threshold": float(selected_threshold),
                "metrics_at_selected_threshold": test_selected,
                "fixed": fixed_test,
            },
        }
    all_results["threshold_selection"] = {
        "model": selection_tag,
        "criterion": "maximum line-level F1 on clean validation",
        "threshold": float(selected_threshold),
    }
    all_results["paired_test_delta_at_selected_threshold"] = (
        paired_repository_bootstrap_delta(
            datasets["test"],
            scores_by_model[model_tags[0]]["test"],
            scores_by_model[model_tags[1]]["test"],
            selected_threshold,
            repeats,
        )
    )

    audit_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "reports", "creddata_dedup_v1_data_audit.json"
    )
    with open(audit_path, "r", encoding="utf-8") as audit_file:
        audit = json.load(audit_file)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_card_path = os.path.join(
        base_dir, "models", "experiments", "creddata_dedup_v1", "model_card.json"
    )
    with open(model_card_path, "r", encoding="utf-8") as model_card_file:
        model_card = json.load(model_card_file)
    audit["training_details"] = {
        "selected_model": model_card["selected_model"],
        "n_train_candidates": model_card["n_train_candidates"],
        "n_train_repositories": model_card["n_train_repos"],
        "n_features": model_card["n_features"],
        "validation_log_loss": model_card["validation_metrics_selection"][
            model_card["selected_model"]
        ]["log_loss"],
    }

    os.makedirs(output_dir, exist_ok=True)
    result_json = {
        "model_tags": list(model_tags),
        "threshold_selection": all_results["threshold_selection"],
        "training_details": audit["training_details"],
        "bootstrap_repeats": repeats,
        "bootstrap_seed": SEED,
        "bootstrap_unit": "repository",
        "test_is_exploratory": True,
        "results": all_results,
    }
    with open(output_path, "w", encoding="utf-8") as result_file:
        json.dump(result_json, result_file, ensure_ascii=False, indent=2)
    write_report(report_path, audit, all_results, model_tags)
    with open(access_path, "w", encoding="utf-8") as access_log:
        access_log.write(
            f"{datetime.datetime.now().isoformat(timespec='seconds')}\t"
            f"split=test_clean\tmodels={','.join(model_tags)}\t"
            f"exploratory=true\n"
        )
    with open(
        os.path.join(base_dir, "reports", "test_access_log.txt"),
        "a",
        encoding="utf-8",
    ) as access_log:
        access_log.write(
            f"{datetime.datetime.now().isoformat(timespec='seconds')}\t"
            f"models={','.join(model_tags)}\t"
            "sources=creddata_dedup_v1_clean_test\t"
            f"threshold={selected_threshold:.6f}\t"
            f"bootstrap={repeats}\texploratory=true\n"
        )
    print(f"Exploratory test sensitivity report: {report_path}")
    print(f"Metrics JSON: {output_path}")
    for tag in model_tags:
        metrics = all_results[tag]["test"]["metrics_at_selected_threshold"]["metrics"]
        print(
            f"{tag}: val-selected threshold={selected_threshold:.4f}; "
            f"clean-test P={metrics['precision']:.4f}, "
            f"R={metrics['recall']:.4f}, F1={metrics['f1']:.4f}, "
            f"FPR={metrics['fpr']:.4f}, PR-AUC={metrics['pr_auc']:.4f}"
        )


def main():
    parser = argparse.ArgumentParser(
        description="Run exploratory evaluation on a deduplicated CredData set."
    )
    parser.add_argument(
        "--data-dir",
        default=None,
        help="Experiment data directory containing external/creddata.csv",
    )
    parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS))
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAP_REPEATS)
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()
    if args.bootstrap < 100:
        raise ValueError("Use at least 100 repository bootstrap replicates.")

    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    data_dir = args.data_dir or os.path.join(
        base_dir, "data", "experiments", "creddata_dedup_v1"
    )
    output_dir = args.output_dir or os.path.join(
        base_dir, "reports", "creddata_dedup_v1_final"
    )
    run_evaluation(data_dir, args.models, output_dir, args.bootstrap)


if __name__ == "__main__":
    main()
