#!/usr/bin/env python3
"""Generate paper-ready figures (Pareto, subject robustness, ROC/PR, calibration).

Uses analysis outputs only (no retraining) and joins metrics/params via run_dir.
"""
from __future__ import annotations

import argparse
import pathlib
from typing import Dict, List, Optional, Sequence, Tuple

import matplotlib.pyplot as plt
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.metrics import auc, average_precision_score, precision_recall_curve, roc_curve

plt.switch_backend("Agg")

TARGET_ROC_RUNS = ["AMSNetV2", "No MSPA (fixed)", "No TFCL (fixed)"]


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate paper figures from analysis outputs.")
    parser.add_argument("--analysis-dir", type=pathlib.Path, default=pathlib.Path("logs/analysis"))
    parser.add_argument("--out-dir", type=pathlib.Path, default=pathlib.Path("docs/figures/paper"))
    return parser.parse_args(argv)


def normalize_run_dir(path_val: Optional[str], base_dir: pathlib.Path) -> Optional[str]:
    if not path_val:
        return None
    try:
        path = pathlib.Path(path_val)
    except Exception:
        path = pathlib.Path(str(path_val))
    if not path.is_absolute():
        path = (base_dir / path).resolve()
    else:
        path = path.resolve()
    return str(path)


def load_metrics_with_params(analysis_dir: pathlib.Path) -> pd.DataFrame:
    base_dir = pathlib.Path.cwd()
    metrics_path = analysis_dir / "metrics_summary.csv"
    params_path = analysis_dir / "param_counts.csv"
    metrics_df = pd.read_csv(metrics_path)
    if "run_dir" not in metrics_df.columns:
        metrics_df["run_dir"] = None
    metrics_df["run_dir_abs"] = metrics_df["run_dir"].apply(lambda x: normalize_run_dir(x, base_dir))

    param_df = pd.read_csv(params_path) if params_path.exists() else pd.DataFrame()
    if param_df.empty:
        metrics_df["params_m"] = None
        return metrics_df
    if "run_dir" not in param_df.columns:
        param_df["run_dir"] = param_df["ckpt"].apply(lambda x: pathlib.Path(x).parent.as_posix())
    param_df["run_dir_abs"] = param_df["run_dir"].apply(lambda x: normalize_run_dir(x, base_dir))
    param_df["params_m"] = param_df["param_count"].apply(lambda x: float(x) / 1e6 if pd.notna(x) else None)
    param_agg = (
        param_df.groupby("run_dir_abs")["params_m"].median().reset_index()
        if not param_df.empty
        else pd.DataFrame(columns=["run_dir_abs", "params_m"])
    )
    merged = metrics_df.merge(param_agg, on="run_dir_abs", how="left", suffixes=("", "_params"))
    return merged


def plot_pareto(df: pd.DataFrame, out_path: pathlib.Path) -> None:
    subset = df.dropna(subset=["params_m", "accuracy_mean"])
    if subset.empty:
        return
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.scatter(subset["params_m"], subset["accuracy_mean"], color="#4B8BBE")
    for _, row in subset.iterrows():
        ax.annotate(row["run"], (row["params_m"], row["accuracy_mean"]), textcoords="offset points", xytext=(4, 4), fontsize=8)
    highlight = subset[subset["run"] == "No MSPA (fixed)"]
    baseline = subset[subset["run"] == "AMSNetV2"]
    if not highlight.empty:
        ax.scatter(highlight["params_m"], highlight["accuracy_mean"], color="#D62728", zorder=5, label="No MSPA (fixed)")
        if not baseline.empty:
            base_params = baseline.iloc[0]["params_m"]
            highlight_params = highlight.iloc[0]["params_m"]
            drop_pct = 100.0 * (base_params - highlight_params) / base_params if base_params else 0.0
            ax.annotate(
                f"-{drop_pct:.1f}% params",
                (highlight_params, highlight.iloc[0]["accuracy_mean"]),
                textcoords="offset points",
                xytext=(10, -10),
                fontsize=9,
                color="#D62728",
            )
    ax.set_xlabel("Params (M)")
    ax.set_ylabel("Accuracy")
    ax.set_title("Pareto: Params vs Accuracy")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_subject_box(subject_path: pathlib.Path, run_order: List[str], out_path: pathlib.Path) -> None:
    if not subject_path.exists():
        return
    df = pd.read_csv(subject_path)
    if df.empty or "fall_recall" not in df.columns:
        return
    grouped = [df[df["run"] == run] for run in run_order if run in df["run"].unique()]
    labels = [g.iloc[0]["run"] for g in grouped if not g.empty]
    data = [g["fall_recall"].tolist() for g in grouped if not g.empty]
    if not data:
        return
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.boxplot(data, labels=labels, showmeans=True)
    ax.set_ylabel("Fall recall")
    ax.set_title("Subject-level fall recall (per run)")
    ax.set_ylim(0, 1)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def load_errors_for_run(run_dir: pathlib.Path) -> Optional[Tuple[List[int], List[float]]]:
    y_true_all: List[int] = []
    prob_all: List[float] = []
    for err_path in run_dir.glob("errors_seed*_loso_*.csv"):
        df = pd.read_csv(err_path)
        prob_col = "prob_fall" if "prob_fall" in df.columns else "y_pred_prob" if "y_pred_prob" in df.columns else None
        if prob_col is None or "y_true" not in df.columns:
            continue
        y_true_all.extend(df["y_true"].astype(int).tolist())
        prob_all.extend(df[prob_col].astype(float).tolist())
    if not y_true_all or not prob_all:
        return None
    return y_true_all, prob_all


def plot_roc_pr(run_dirs: Dict[str, str], out_path: pathlib.Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    has_data = False
    for run in TARGET_ROC_RUNS:
        if run not in run_dirs:
            continue
        data = load_errors_for_run(pathlib.Path(run_dirs[run]))
        if data is None:
            continue
        y_true, probs = data
        fpr, tpr, _ = roc_curve(y_true, probs)
        precision, recall, _ = precision_recall_curve(y_true, probs)
        roc_auc_val = auc(fpr, tpr)
        ap = average_precision_score(y_true, probs)
        axes[0].plot(fpr, tpr, label=f"{run} (AUC={roc_auc_val:.3f})")
        axes[1].plot(recall, precision, label=f"{run} (AP={ap:.3f})")
        has_data = True
    if not has_data:
        plt.close(fig)
        return
    axes[0].plot([0, 1], [0, 1], linestyle="--", color="gray", alpha=0.6)
    axes[0].set_xlabel("FPR")
    axes[0].set_ylabel("TPR")
    axes[0].set_title("ROC")
    axes[0].set_xlim(0, 1)
    axes[0].set_ylim(0, 1)

    axes[1].set_xlabel("Recall")
    axes[1].set_ylabel("Precision")
    axes[1].set_title("PR")
    axes[1].set_xlim(0, 1)
    axes[1].set_ylim(0, 1)

    axes[0].grid(True, linestyle="--", alpha=0.4)
    axes[1].grid(True, linestyle="--", alpha=0.4)
    axes[0].legend()
    axes[1].legend()
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def plot_calibration(run_dirs: Dict[str, str], out_path: pathlib.Path) -> None:
    fig, ax = plt.subplots(figsize=(6, 5))
    has_data = False
    for run in TARGET_ROC_RUNS:
        if run not in run_dirs:
            continue
        data = load_errors_for_run(pathlib.Path(run_dirs[run]))
        if data is None:
            continue
        y_true, probs = data
        prob_true, prob_pred = calibration_curve(y_true, probs, n_bins=10, strategy="quantile")
        ax.plot(prob_pred, prob_true, marker="o", label=run)
        has_data = True
    if not has_data:
        plt.close(fig)
        return
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", alpha=0.6)
    ax.set_xlabel("Predicted probability")
    ax.set_ylabel("Observed frequency")
    ax.set_title("Calibration")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend()
    fig.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300)
    plt.close(fig)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    merged = load_metrics_with_params(args.analysis_dir)
    run_dirs = {row["run"]: row["run_dir_abs"] for _, row in merged.iterrows() if pd.notna(row.get("run_dir_abs"))}
    run_order = merged["run"].tolist()

    plot_pareto(merged, args.out_dir / "fig_pareto_params_accuracy.png")
    plot_subject_box(args.analysis_dir / "subject_recall.csv", run_order, args.out_dir / "fig_subject_box_fall_recall.png")
    plot_roc_pr(run_dirs, args.out_dir / "fig_roc_pr.png")
    plot_calibration(run_dirs, args.out_dir / "fig_calibration.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
