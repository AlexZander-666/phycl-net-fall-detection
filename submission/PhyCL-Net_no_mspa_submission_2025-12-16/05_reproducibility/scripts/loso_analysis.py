#!/usr/bin/env python3
"""LOSO results analyzer for SisFall experiments.

This helper uses `errors_seed*_loso_*.csv` (probabilities source of truth) and
`split_stats_seed*.json` artifacts under `大创/outputs/**` to fill analysis tables
without retraining models.
"""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import re
import statistics
from typing import Dict, List, Optional, Sequence, Tuple

import pandas as pd

try:
    import torch  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    torch = None

try:
    from scipy import stats  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    stats = None

try:
    from check_run_completeness import validate_run as gate_validate_run  # type: ignore
except ImportError:  # pragma: no cover - optional dependency
    gate_validate_run = None

# Default runs (baselines + fixed rerun ablations).
DEFAULT_RUNS: Dict[str, str] = {
    "AMSNetV2": "stage1_amsv2_final",
    "InceptionTime": "stage1_inceptiontime_final",
    "TCN": "stage1_tcn_final",
    "Transformer": "stage1_transformer_final",
    "ResNet": "stage1_resnet_final",
    "LSTM": "stage1_lstm_final",
    "No MSPA (fixed)": "rerun_ablation_no_mspa_final",
    "No TFCL (fixed)": "rerun_ablation_no_tfcl_final",
}

PRIMARY_METRICS = [
    "accuracy",
    "macro_f1",
    "fall_f1",
    "sensitivity",
    "specificity",
    "roc_auc",
    "pr_auc",
    "g_mean",
]

PAIRWISE_DEFAULTS = [
    "AMSNetV2:No TFCL (fixed)",
    "AMSNetV2:No MSPA (fixed)",
    "AMSNetV2:InceptionTime",
]

ERROR_FILE_RE = re.compile(r"errors_seed(?P<seed>\d+)_loso_(?P<subject>.+)\.csv")


def mean_std_ci(values: Sequence[float]) -> Tuple[float, float, float, float]:
    cleaned = [v for v in values if v is not None and math.isfinite(v)]
    if not cleaned:
        return 0.0, 0.0, 0.0, 0.0
    mean_val = statistics.mean(cleaned)
    std_val = statistics.stdev(cleaned) if len(cleaned) > 1 else 0.0
    se_val = std_val / math.sqrt(len(cleaned)) if len(cleaned) > 1 else 0.0
    if len(cleaned) > 1:
        if stats:
            t_val = stats.t.ppf(0.975, len(cleaned) - 1)
        else:
            t_val = 1.96
        ci_half = t_val * se_val
    else:
        ci_half = 0.0
    return mean_val, std_val, se_val, ci_half


def trapezoid_area(x: Sequence[float], y: Sequence[float]) -> float:
    area = 0.0
    for i in range(len(x) - 1):
        width = x[i + 1] - x[i]
        area += width * (y[i] + y[i + 1]) / 2.0
    return area


def roc_curve_basic(y_true: Sequence[int], y_score: Sequence[float]) -> Tuple[List[float], List[float], List[float]]:
    paired = sorted(zip(y_score, y_true), key=lambda item: item[0], reverse=True)
    pos = sum(1 for _, label in paired if label == 1) or 1
    neg = len(paired) - pos or 1
    tp = fp = 0
    fpr: List[float] = [0.0]
    tpr: List[float] = [0.0]
    thresholds: List[float] = []
    for score, label in paired:
        thresholds.append(score)
        if label == 1:
            tp += 1
        else:
            fp += 1
        fpr.append(fp / neg)
        tpr.append(tp / pos)
    thresholds.append(-math.inf)
    return fpr, tpr, thresholds


def pr_curve_basic(y_true: Sequence[int], y_score: Sequence[float]) -> Tuple[List[float], List[float]]:
    paired = sorted(zip(y_score, y_true), key=lambda item: item[0], reverse=True)
    pos = sum(1 for _, label in paired if label == 1) or 1
    tp = fp = 0
    precision: List[float] = [1.0]
    recall: List[float] = [0.0]
    for score, label in paired:
        if label == 1:
            tp += 1
        else:
            fp += 1
        precision.append(tp / (tp + fp))
        recall.append(tp / pos)
    return precision, recall


def confusion_counts(y_true: Sequence[int], y_pred: Sequence[int]) -> Dict[str, int]:
    tp = tn = fp = fn = 0
    for t_val, p_val in zip(y_true, y_pred):
        if t_val == 1 and p_val == 1:
            tp += 1
        elif t_val == 0 and p_val == 0:
            tn += 1
        elif t_val == 0 and p_val == 1:
            fp += 1
        else:
            fn += 1
    return {"tp": tp, "tn": tn, "fp": fp, "fn": fn}


def per_class_metrics(conf: Dict[str, int]) -> Dict[str, float]:
    tp, tn, fp, fn = conf["tp"], conf["tn"], conf["fp"], conf["fn"]
    precision_pos = tp / (tp + fp) if (tp + fp) else 0.0
    recall_pos = tp / (tp + fn) if (tp + fn) else 0.0
    f1_pos = (2 * precision_pos * recall_pos / (precision_pos + recall_pos)) if (precision_pos + recall_pos) else 0.0
    precision_neg = tn / (tn + fn) if (tn + fn) else 0.0
    recall_neg = tn / (tn + fp) if (tn + fp) else 0.0
    f1_neg = (2 * precision_neg * recall_neg / (precision_neg + recall_neg)) if (precision_neg + recall_neg) else 0.0
    return {
        "precision_pos": precision_pos,
        "recall_pos": recall_pos,
        "f1_pos": f1_pos,
        "precision_neg": precision_neg,
        "recall_neg": recall_neg,
        "f1_neg": f1_neg,
    }


def fold_metrics_from_arrays(y_true: Sequence[int], y_pred: Sequence[int], y_prob: Sequence[float]) -> Dict[str, float]:
    if not y_true or not y_pred:
        return {}
    conf = confusion_counts(y_true, y_pred)
    per_cls = per_class_metrics(conf)
    fpr, tpr, _ = roc_curve_basic(y_true, y_prob)
    precision, recall = pr_curve_basic(y_true, y_prob)
    acc = sum(int(t == p) for t, p in zip(y_true, y_pred)) / float(len(y_true))
    macro_f1 = (per_cls["f1_pos"] + per_cls["f1_neg"]) / 2.0
    return {
        "accuracy": acc,
        "macro_f1": macro_f1,
        "fall_f1": per_cls["f1_pos"],
        "sensitivity": per_cls["recall_pos"],
        "specificity": per_cls["recall_neg"],
        "roc_auc": trapezoid_area(fpr, tpr),
        "pr_auc": trapezoid_area(recall, precision),
        "g_mean": math.sqrt(per_cls["recall_pos"] * per_cls["recall_neg"]) if per_cls["recall_pos"] and per_cls["recall_neg"] else 0.0,
    }


def tpr_at_fpr(fpr: Sequence[float], tpr: Sequence[float], target_fpr: float) -> Tuple[float, float]:
    best_tpr = 0.0
    best_threshold_idx = -1
    for idx, fpr_val in enumerate(fpr):
        if fpr_val <= target_fpr and tpr[idx] >= best_tpr:
            best_tpr = tpr[idx]
            best_threshold_idx = idx
    threshold = best_threshold_idx if best_threshold_idx >= 0 else None
    return best_tpr, threshold if threshold is not None else -1


def fpr_at_tpr(fpr: Sequence[float], tpr: Sequence[float], target_tpr: float) -> Tuple[float, float]:
    best_fpr = 1.0
    best_threshold_idx = -1
    for idx, tpr_val in enumerate(tpr):
        if tpr_val >= target_tpr and fpr[idx] <= best_fpr:
            best_fpr = fpr[idx]
            best_threshold_idx = idx
    threshold = best_threshold_idx if best_threshold_idx >= 0 else -1
    return best_fpr, threshold if threshold is not None else -1


def cohen_d(diff: Sequence[float]) -> float:
    if not diff:
        return 0.0
    mean_val = statistics.mean(diff)
    std_val = statistics.stdev(diff) if len(diff) > 1 else 0.0
    return mean_val / std_val if std_val else 0.0


def paired_test(a: Sequence[float], b: Sequence[float]) -> Dict[str, float]:
    if len(a) != len(b):
        raise ValueError("Paired test requires equal-length sequences")
    diff = [x - y for x, y in zip(a, b)]
    mean_val, std_val, se_val, ci_half = mean_std_ci(diff)
    p_val = None
    if len(diff) > 1 and stats:
        max_abs = max(abs(d) for d in diff)
        if max_abs < 1e-12:
            p_val = 1.0
        else:
            try:
                _, p_val = stats.wilcoxon(diff)
            except Exception:
                try:
                    _, p_val = stats.ttest_rel(a, b)
                except Exception:
                    p_val = None
    return {
        "mean_diff": mean_val,
        "std_diff": std_val,
        "ci_lower": mean_val - ci_half,
        "ci_upper": mean_val + ci_half,
        "p_value": p_val if p_val is not None else float("nan"),
        "effect_size_d": cohen_d(diff),
    }


def write_csv(rows: Sequence[Dict[str, object]], path: pathlib.Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class ExperimentRun:
    def __init__(self, name: str, root: pathlib.Path, rel_path: str) -> None:
        self.name = name
        self.root = root
        self.path = root / rel_path
        self.seed_fold_metrics: Dict[int, Dict[str, Dict[str, float]]] = {}
        self.fold_subjects: Dict[int, Dict[str, str]] = {}
        self.predictions: Dict[int, Dict[str, List]] = {}
        self.split_stats: Dict[int, dict] = {}
        self.ckpts: List[pathlib.Path] = []

    def hydrate(self) -> None:
        self._load_errors()
        self._load_split_stats()
        self._load_ckpts()

    def _load_errors(self) -> None:
        for err_path in sorted(self.path.glob("errors_seed*_loso_*.csv")):
            m = ERROR_FILE_RE.match(err_path.name)
            if not m:
                continue
            seed = int(m.group("seed"))
            subject = m.group("subject")
            fold_name = f"loso_{subject}"
            df = pd.read_csv(err_path)
            prob_col = "prob_fall" if "prob_fall" in df.columns else "y_pred_prob" if "y_pred_prob" in df.columns else None
            if prob_col is None or "y_true" not in df.columns:
                continue
            y_true = df["y_true"].astype(int).tolist()
            if "y_pred" in df.columns:
                y_pred = df["y_pred"].astype(int).tolist()
            else:
                y_pred = [1 if p >= 0.5 else 0 for p in df[prob_col].astype(float).tolist()]
            y_prob = df[prob_col].astype(float).tolist()
            metrics = fold_metrics_from_arrays(y_true, y_pred, y_prob)
            if metrics:
                self.seed_fold_metrics.setdefault(seed, {})[fold_name] = metrics
                self.fold_subjects.setdefault(seed, {})[fold_name] = subject
            pred_entry = self.predictions.setdefault(
                seed, {"y_true": [], "y_pred": [], "y_prob": [], "subject": [], "fold": []}
            )
            pred_entry["y_true"].extend(y_true)
            pred_entry["y_pred"].extend(y_pred)
            pred_entry["y_prob"].extend(y_prob)
            pred_entry["subject"].extend([subject] * len(y_true))
            pred_entry["fold"].extend([fold_name] * len(y_true))

    def _load_split_stats(self) -> None:
        for split_path in self.path.glob("split_stats_seed*.json"):
            import json

            seed = int(split_path.stem.split("seed")[-1])
            self.split_stats[seed] = json.loads(split_path.read_text(encoding="utf-8"))

    def _load_ckpts(self) -> None:
        for ckpt in self.path.glob("ckpt_best_seed*.pth"):
            self.ckpts.append(ckpt)

    def _augment_fold_metrics_from_predictions(self) -> None:
        if not self.predictions:
            return
        for seed, preds in self.predictions.items():
            y_true = preds.get("y_true") or []
            y_prob = preds.get("y_prob") or []
            folds = preds.get("fold") or []
            if not y_true or not y_prob or not folds:
                continue
            fold_buckets: Dict[object, Dict[str, List[float]]] = {}
            for t_val, p_val, fold_name in zip(y_true, y_prob, folds):
                bucket = fold_buckets.setdefault(fold_name, {"y_true": [], "y_prob": []})
                bucket["y_true"].append(int(t_val))
                bucket["y_prob"].append(float(p_val))
            for fold_name, payload in fold_buckets.items():
                fpr, tpr, _ = roc_curve_basic(payload["y_true"], payload["y_prob"])
                precision, recall = pr_curve_basic(payload["y_true"], payload["y_prob"])
                roc_auc = trapezoid_area(fpr, tpr)
                pr_auc = trapezoid_area(recall, precision)
                fold_metrics = self.seed_fold_metrics.setdefault(seed, {}).setdefault(fold_name, {})
                fold_metrics["roc_auc"] = roc_auc
                fold_metrics["pr_auc"] = pr_auc


def resolve_run_map(run_args: Sequence[str]) -> Dict[str, str]:
    resolved: Dict[str, str] = {}
    args_list = [item for item in run_args if item] if run_args else list(DEFAULT_RUNS.keys())
    for arg in args_list:
        if "=" in arg:
            name, rel = arg.split("=", 1)
        else:
            name, rel = arg, DEFAULT_RUNS.get(arg, arg)
        resolved[name.strip()] = rel.strip()
    return resolved


def gather_runs(root: pathlib.Path, run_args: Sequence[str], run_map: Optional[Dict[str, str]] = None) -> Dict[str, ExperimentRun]:
    runs: Dict[str, ExperimentRun] = {}
    resolved = run_map or resolve_run_map(run_args)
    for name, rel in resolved.items():
        run = ExperimentRun(name.strip(), root, rel.strip())
        run.hydrate()
        if run.seed_fold_metrics:
            runs[name.strip()] = run
    return runs


def per_fold_rows(run: ExperimentRun, metrics: Sequence[str]) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for seed, fold_map in run.seed_fold_metrics.items():
        for fold_name, metric_vals in fold_map.items():
            row = {
                "run": run.name,
                "seed": seed,
                "fold": fold_name,
                "test_subject": run.fold_subjects.get(seed, {}).get(fold_name, ""),
            }
            for metric in metrics:
                row[metric] = metric_vals.get(metric)
            rows.append(row)
    return rows


def per_fold_aggregated(run: ExperimentRun, metrics: Sequence[str]) -> List[Dict[str, object]]:
    fold_names: set[str] = set()
    for fold_map in run.seed_fold_metrics.values():
        fold_names.update(fold_map.keys())
    rows: List[Dict[str, object]] = []
    for fold_name in sorted(fold_names):
        row = {"run": run.name, "fold": fold_name}
        for metric in metrics:
            values = []
            for fold_map in run.seed_fold_metrics.values():
                if metric in fold_map.get(fold_name, {}):
                    values.append(fold_map[fold_name][metric])
            mean_val, std_val, _, _ = mean_std_ci(values)
            row[metric] = mean_val
            row[f"{metric}_std"] = std_val
            row[f"{metric}_n"] = len(values)
        row["test_subject"] = (
            next(iter(run.fold_subjects.values())).get(fold_name, "") if run.fold_subjects else ""
        )
        rows.append(row)
    return rows


def summary_rows(run: ExperimentRun, metrics: Sequence[str]) -> List[Dict[str, object]]:
    aggregated = per_fold_aggregated(run, metrics)
    rows: List[Dict[str, object]] = []
    summary: Dict[str, object] = {"run": run.name, "run_dir": str(run.path)}
    for metric in metrics:
        vals = [row[metric] for row in aggregated if row.get(metric) is not None]
        mean_val, std_val, se_val, ci_half = mean_std_ci(vals)
        summary[f"{metric}_mean"] = mean_val
        summary[f"{metric}_std"] = std_val
        summary[f"{metric}_se"] = se_val
        summary[f"{metric}_ci_lower"] = mean_val - ci_half
        summary[f"{metric}_ci_upper"] = mean_val + ci_half
        summary[f"{metric}_n_folds"] = len(vals)
    rows.append(summary)
    return rows


def paired_rows(runs: Dict[str, ExperimentRun], metrics: Sequence[str], pairs: Sequence[str]) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for pair in pairs:
        if ":" not in pair:
            continue
        a_name, b_name = [p.strip() for p in pair.split(":", 1)]
        if a_name not in runs or b_name not in runs:
            continue
        a_folds = per_fold_aggregated(runs[a_name], metrics)
        b_folds = per_fold_aggregated(runs[b_name], metrics)
        for metric in metrics:
            aligned_a, aligned_b = [], []
            fold_to_metric = {row["fold"]: row.get(metric) for row in a_folds}
            for row in b_folds:
                if row["fold"] in fold_to_metric and row.get(metric) is not None and fold_to_metric[row["fold"]] is not None:
                    aligned_a.append(fold_to_metric[row["fold"]])
                    aligned_b.append(row[metric])
            if not aligned_a or len(aligned_a) != len(aligned_b):
                continue
            stats_row = paired_test(aligned_a, aligned_b)
            stats_row.update({"metric": metric, "run_a": a_name, "run_b": b_name, "n_folds": len(aligned_a)})
            rows.append(stats_row)
    return rows


def confusion_rows(run: ExperimentRun) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for seed, preds in run.predictions.items():
        y_true = preds.get("y_true") or []
        y_pred = preds.get("y_pred") or []
        y_prob = preds.get("y_prob") or []
        if not y_true or not y_pred:
            continue
        conf = confusion_counts(y_true, y_pred)
        per_cls = per_class_metrics(conf)
        fpr, tpr, _ = roc_curve_basic(y_true, y_prob)
        precision, recall = pr_curve_basic(y_true, y_prob)
        row = {
            "run": run.name,
            "seed": seed,
            "tp": conf["tp"],
            "tn": conf["tn"],
            "fp": conf["fp"],
            "fn": conf["fn"],
            "precision_pos": per_cls["precision_pos"],
            "recall_pos": per_cls["recall_pos"],
            "f1_pos": per_cls["f1_pos"],
            "precision_neg": per_cls["precision_neg"],
            "recall_neg": per_cls["recall_neg"],
            "f1_neg": per_cls["f1_neg"],
            "roc_auc_recalc": trapezoid_area(fpr, tpr),
            "pr_auc_recalc": trapezoid_area(recall, precision),
        }
        tpr95, _ = tpr_at_fpr(fpr, tpr, 0.05)
        tpr99, _ = tpr_at_fpr(fpr, tpr, 0.01)
        fpr95, _ = fpr_at_tpr(fpr, tpr, 0.95)
        fpr99, _ = fpr_at_tpr(fpr, tpr, 0.99)
        row.update({"tpr_at_fpr5": tpr95, "tpr_at_fpr1": tpr99, "fpr_at_tpr95": fpr95, "fpr_at_tpr99": fpr99})
        rows.append(row)
    return rows


def subject_rows(run: ExperimentRun) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for seed, preds in run.predictions.items():
        y_true = preds.get("y_true") or []
        y_pred = preds.get("y_pred") or []
        subjects = preds.get("subject") or []
        if not subjects:
            continue
        subj_stats: Dict[str, Dict[str, int]] = {}
        for t_val, p_val, subj in zip(y_true, y_pred, subjects):
            stats = subj_stats.setdefault(subj, {"pos": 0, "tp": 0, "total": 0, "correct": 0})
            stats["total"] += 1
            stats["correct"] += int(t_val == p_val)
            if t_val == 1:
                stats["pos"] += 1
                if p_val == 1:
                    stats["tp"] += 1
        for subj, stats in subj_stats.items():
            recall = stats["tp"] / stats["pos"] if stats["pos"] else 0.0
            acc = stats["correct"] / stats["total"] if stats["total"] else 0.0
            rows.append({"run": run.name, "seed": seed, "subject": subj, "fall_recall": recall, "accuracy": acc})
    return rows


def top_error_rows(run: ExperimentRun, k: int = 5) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    for seed, preds in run.predictions.items():
        y_true = preds.get("y_true") or []
        y_pred = preds.get("y_pred") or []
        y_prob = preds.get("y_prob") or []
        subjects = preds.get("subject") or []
        folds = preds.get("fold") or []
        mistakes = []
        for idx, (t_val, p_val) in enumerate(zip(y_true, y_pred)):
            if t_val == p_val:
                continue
            mistakes.append(
                {
                    "idx": idx,
                    "y_true": t_val,
                    "y_pred": p_val,
                    "y_prob": y_prob[idx] if idx < len(y_prob) else None,
                    "subject": subjects[idx] if idx < len(subjects) else "",
                    "fold": folds[idx] if idx < len(folds) else "",
                    "type": "fp" if p_val == 1 else "fn",
                }
            )
        fps = sorted([m for m in mistakes if m["type"] == "fp"], key=lambda m: m["y_prob"] or 0.0, reverse=True)[:k]
        fns = sorted(
            [m for m in mistakes if m["type"] == "fn"], key=lambda m: m["y_prob"] if m["y_prob"] is not None else 1.0
        )[:k]
        for item in fps + fns:
            rows.append(
                {
                    "run": run.name,
                    "seed": seed,
                    "idx": item["idx"],
                    "fold": item["fold"],
                    "subject": item["subject"],
                    "y_true": item["y_true"],
                    "y_pred": item["y_pred"],
                    "y_prob": item["y_prob"],
                    "type": item["type"],
                }
            )
    return rows


def split_rows(run: ExperimentRun) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    if not run.split_stats:
        return rows
    seed_refs = sorted(run.split_stats.keys())
    for seed in seed_refs:
        split = run.split_stats[seed]
        for fold_name, payload in split.items():
            for split_name in ("train", "val", "test"):
                block = payload.get(split_name, {})
                rows.append(
                    {
                        "run": run.name,
                        "seed": seed,
                        "fold": fold_name,
                        "split": split_name,
                        "total": block.get("total", 0),
                        "label_0": (block.get("label_counts") or {}).get("0", 0),
                        "label_1": (block.get("label_counts") or {}).get("1", 0),
                        "subjects": ",".join(sorted((block.get("subject_counts") or {}).keys())),
                    }
                )
    return rows


def param_rows(run: ExperimentRun) -> List[Dict[str, object]]:
    rows: List[Dict[str, object]] = []
    if not torch or not run.ckpts:
        return rows
    for ckpt in run.ckpts:
        try:
            load_kwargs = {"map_location": "cpu"}
            try:
                state = torch.load(ckpt, weights_only=True, **load_kwargs)  # type: ignore[call-arg]
            except Exception:
                state = torch.load(ckpt, **load_kwargs)
            state_dict = None
            if isinstance(state, dict):
                if "state_dict" in state:
                    state_dict = state["state_dict"]
                elif "model_state_dict" in state:
                    state_dict = state["model_state_dict"]
                elif "model_state" in state:
                    state_dict = state["model_state"]
                else:
                    state_dict = {k: v for k, v in state.items() if hasattr(v, "numel")}
            else:
                state_dict = state
            param_count = 0
            if isinstance(state_dict, dict):
                for tensor in state_dict.values():
                    if hasattr(tensor, "numel"):
                        param_count += int(tensor.numel())
            rows.append({"run": run.name, "run_dir": str(run.path), "ckpt": str(ckpt), "param_count": param_count})
        except Exception:
            continue
    return rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Analyze LOSO results and emit tables for docs/3.md gaps.")
    parser.add_argument(
        "--root",
        type=pathlib.Path,
        default=pathlib.Path("大创/outputs"),
        help="Root directory containing experiment outputs.",
    )
    parser.add_argument(
        "--experiments",
        type=str,
        default=None,
        help="Comma separated list of run names or name=relative/path. Defaults to docs/res.md runs.",
    )
    parser.add_argument(
        "--pairs",
        type=str,
        default=",".join(PAIRWISE_DEFAULTS),
        help="Comma separated paired comparisons (runA:runB).",
    )
    parser.add_argument(
        "--output-dir",
        type=pathlib.Path,
        default=pathlib.Path("logs/analysis"),
        help="Where to write CSV summaries.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Require run completeness gate to pass before analysis (uses errors_seed*_loso_*.csv).",
    )
    parser.add_argument(
        "--with-params",
        action="store_true",
        help="Also load ckpt_best_seed*.pth to estimate parameter counts (skipped by default to save time).",
    )
    args = parser.parse_args(argv)
    run_args = [item.strip() for item in args.experiments.split(",")] if args.experiments else []
    run_map = resolve_run_map(run_args)
    if args.strict:
        if gate_validate_run is None:
            raise SystemExit("Strict mode requested but check_run_completeness.py is not importable.")
        for run_name, rel in run_map.items():
            run_dir = pathlib.Path(rel)
            if not run_dir.is_absolute():
                run_dir = args.root / run_dir
            status, reasons, _ = gate_validate_run(run_name, str(run_dir))
            if status != "PASS":
                reason_text = ";".join(reasons)
                raise SystemExit(f"[strict] {run_name} failed completeness gate: {reason_text}")
    runs = gather_runs(args.root, run_args, run_map=run_map)
    if not runs:
        raise SystemExit("No runs found; check --root or --experiments")
    pairs = [item.strip() for item in args.pairs.split(",") if item.strip()]
    per_fold_all: List[Dict[str, object]] = []
    per_fold_agg_all: List[Dict[str, object]] = []
    summary_all: List[Dict[str, object]] = []
    conf_all: List[Dict[str, object]] = []
    subject_all: List[Dict[str, object]] = []
    errors_all: List[Dict[str, object]] = []
    splits_all: List[Dict[str, object]] = []
    params_all: List[Dict[str, object]] = []
    for run in runs.values():
        per_fold_all.extend(per_fold_rows(run, PRIMARY_METRICS))
        per_fold_agg_all.extend(per_fold_aggregated(run, PRIMARY_METRICS))
        summary_all.extend(summary_rows(run, PRIMARY_METRICS))
        conf_all.extend(confusion_rows(run))
        subject_all.extend(subject_rows(run))
        errors_all.extend(top_error_rows(run))
        splits_all.extend(split_rows(run))
        if args.with_params:
            params_all.extend(param_rows(run))
    paired_all = paired_rows(runs, PRIMARY_METRICS, pairs)
    write_csv(per_fold_all, args.output_dir / "metrics_per_fold.csv")
    write_csv(per_fold_agg_all, args.output_dir / "metrics_fold_mean.csv")
    write_csv(summary_all, args.output_dir / "metrics_summary.csv")
    write_csv(paired_all, args.output_dir / "significance.csv")
    write_csv(conf_all, args.output_dir / "confusion_metrics.csv")
    write_csv(subject_all, args.output_dir / "subject_recall.csv")
    write_csv(errors_all, args.output_dir / "top_errors.csv")
    write_csv(splits_all, args.output_dir / "split_audit.csv")
    if args.with_params:
        if not params_all and torch:
            # Fallback: directly scan run directories to ensure param_counts covers fixed ablations.
            for run_name, rel in run_map.items():
                run_dir = pathlib.Path(rel)
                if not run_dir.is_absolute():
                    run_dir = args.root / run_dir
                if not run_dir.exists():
                    continue
                for ckpt in run_dir.glob("ckpt_best_seed*.pth"):
                    try:
                        load_kwargs = {"map_location": "cpu"}
                        try:
                            state = torch.load(ckpt, weights_only=True, **load_kwargs)  # type: ignore[call-arg]
                        except Exception:
                            state = torch.load(ckpt, **load_kwargs)
                        state_dict = None
                        if isinstance(state, dict):
                            if "state_dict" in state:
                                state_dict = state["state_dict"]
                            elif "model_state_dict" in state:
                                state_dict = state["model_state_dict"]
                            elif "model_state" in state:
                                state_dict = state["model_state"]
                            else:
                                state_dict = {k: v for k, v in state.items() if hasattr(v, "numel")}
                        else:
                            state_dict = state
                        param_count = 0
                        if isinstance(state_dict, dict):
                            for tensor in state_dict.values():
                                if hasattr(tensor, "numel"):
                                    param_count += int(tensor.numel())
                        params_all.append({"run": run_name, "run_dir": str(run_dir), "ckpt": str(ckpt), "param_count": param_count})
                    except Exception:
                        continue
        if not params_all:
            existing_path = args.output_dir / "param_counts.csv"
            if existing_path.exists():
                df = pd.read_csv(existing_path)
                if "run_dir" not in df.columns and "ckpt" in df.columns:
                    df["run_dir"] = df["ckpt"].apply(lambda x: str(pathlib.Path(x).parent))
                params_all = df.to_dict("records")
        write_csv(params_all, args.output_dir / "param_counts.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
