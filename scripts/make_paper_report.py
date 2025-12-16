#!/usr/bin/env python3
"""Build a markdown summary for paper writing from analysis outputs (single source of truth)."""
from __future__ import annotations

import argparse
import pathlib
from typing import Dict, List, Optional, Sequence

import pandas as pd


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate paper_report.md from analysis tables.")
    parser.add_argument("--analysis-dir", type=pathlib.Path, default=pathlib.Path("logs/analysis"))
    parser.add_argument("--tables-dir", type=pathlib.Path, default=pathlib.Path("docs/tables"))
    parser.add_argument("--figures-dir", type=pathlib.Path, default=pathlib.Path("docs/figures/paper"))
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path("docs/figures/paper/paper_report.md"))
    return parser.parse_args(argv)


def read_csv(path: pathlib.Path) -> pd.DataFrame:
    return pd.read_csv(path, comment="#") if path.exists() else pd.DataFrame()


def metric_delta(main_df: pd.DataFrame, run_a: str, run_b: str, metric: str) -> Optional[float]:
    row_a = main_df[main_df["run"] == run_a]
    row_b = main_df[main_df["run"] == run_b]
    if row_a.empty or row_b.empty:
        return None
    return float(row_b.iloc[0][f"{metric}_mean"] - row_a.iloc[0][f"{metric}_mean"])


def efficiency_summary(main_df: pd.DataFrame) -> str:
    base = main_df[main_df["run"] == "AMSNetV2"]
    mspa = main_df[main_df["run"] == "No MSPA (fixed)"]
    if base.empty or mspa.empty:
        return "No MSPA (fixed) not found for efficiency summary."
    base_params = float(base.iloc[0].get("params_m", 0))
    mspa_params = float(mspa.iloc[0].get("params_m", 0))
    drop_pct = 100.0 * (base_params - mspa_params) / base_params if base_params else 0.0
    acc_delta = metric_delta(main_df, "AMSNetV2", "No MSPA (fixed)", "accuracy") or 0.0
    f1_delta = metric_delta(main_df, "AMSNetV2", "No MSPA (fixed)", "macro_f1") or 0.0
    return (
        f"No MSPA (fixed): params {mspa_params:.3f}M vs AMSNetV2 {base_params:.3f}M "
        f"({drop_pct:.1f}% drop); Accuracy Δ={acc_delta:+.4f}, Macro-F1 Δ={f1_delta:+.4f}."
    )


def tfcl_summary(main_df: pd.DataFrame, sig_df: pd.DataFrame) -> List[str]:
    rows: List[str] = []
    for metric in ("roc_auc", "pr_auc"):
        delta = metric_delta(main_df, "AMSNetV2", "No TFCL (fixed)", metric)
        p_val = None
        sig_row = sig_df[(sig_df["run_a"] == "AMSNetV2") & (sig_df["run_b"] == "No TFCL (fixed)") & (sig_df["metric"] == metric)]
        if not sig_row.empty:
            p_val = sig_row.iloc[0].get("p_value")
        if delta is None:
            continue
        if p_val is not None:
            rows.append(f"{metric.upper()}: Δ={delta:+.4f}, p={float(p_val):.4f}")
        else:
            rows.append(f"{metric.upper()}: Δ={delta:+.4f}")
    return rows


def worst_subjects(subject_df: pd.DataFrame, run: str, top_k: int = 3) -> List[str]:
    if subject_df.empty:
        return []
    filtered = subject_df[subject_df["run"] == run]
    if filtered.empty:
        return []
    grouped = filtered.groupby("subject")["fall_recall"].mean().reset_index()
    ranked = grouped.sort_values("fall_recall")
    worst = ranked.head(top_k)
    return [f"{row.subject}: {row.fall_recall:.3f}" for row in worst.itertuples(index=False)]


def figure_checks(fig_dir: pathlib.Path) -> List[str]:
    expected = [
        "fig_pareto_params_accuracy.png",
        "fig_subject_box_fall_recall.png",
        "fig_roc_pr.png",
        "fig_calibration.png",
    ]
    statuses = []
    for name in expected:
        path = fig_dir / name
        status = "present" if path.exists() else "missing"
        statuses.append(f"{name}: {status}")
    return statuses


def stopline_status(analysis_dir: pathlib.Path, runs: List[str]) -> str:
    rc_path = analysis_dir / "run_completeness.csv"
    if not rc_path.exists():
        return "run_completeness.csv missing."
    df = pd.read_csv(rc_path)
    fails = df[(df["run_name"].isin(runs)) & (df["status"] != "PASS")]
    return "PASS" if fails.empty else f"FAIL ({len(fails)} failing runs)"


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    main_df = read_csv(args.tables_dir / "paper_main_table.csv")
    safety_df = read_csv(args.tables_dir / "paper_safety_table.csv")
    sig_df = read_csv(args.analysis_dir / "significance.csv")
    subject_df = read_csv(args.analysis_dir / "subject_recall.csv")
    metrics_summary_df = read_csv(args.analysis_dir / "metrics_summary.csv")

    runs = main_df["run"].tolist() if not main_df.empty else []
    lines: List[str] = []
    lines.append("# Paper report (auto-generated)")
    lines.append("")
    if runs:
        run_dir_map: Dict[str, str] = {}
        if not metrics_summary_df.empty and "run_dir" in metrics_summary_df.columns:
            run_dir_map = dict(zip(metrics_summary_df["run"], metrics_summary_df["run_dir"]))
        lines.append("## Runs included")
        for run in runs:
            suffix = f" (`{run_dir_map.get(run)}`)" if run_dir_map else ""
            lines.append(f"- {run}{suffix}")
        lines.append("")

    if not main_df.empty:
        lines.append("## Efficiency claim")
        lines.append(f"- {efficiency_summary(main_df)}")
        lines.append("")

        lines.append("## TFCL claim")
        for entry in tfcl_summary(main_df, sig_df):
            lines.append(f"- {entry}")
        lines.append("")

    if not subject_df.empty:
        lines.append("## Robustness (AMSNetV2 fall_recall)")
        worst = worst_subjects(subject_df, "AMSNetV2", top_k=3)
        if worst:
            lines.append(f"- Worst subjects: {', '.join(worst)}")
        filtered = subject_df[subject_df["run"] == "AMSNetV2"]
        if not filtered.empty:
            lines.append(f"- 25th percentile fall_recall: {filtered['fall_recall'].quantile(0.25):.3f}")
        lines.append("")

    if not safety_df.empty:
        lines.append("## Safety metrics (paper table)")
        for _, row in safety_df.iterrows():
            lines.append(
                f"- {row['run']}: TPR@FPR1={row['tpr_at_fpr1_mean']:.4f}, "
                f"FPR@TPR95={row['fpr_at_tpr95_mean']:.4f}"
            )
        lines.append("")

    lines.append("## Stop-line checks")
    lines.append(f"- Run completeness: {stopline_status(args.analysis_dir, runs)}")
    lines.append("")

    lines.append("## Figures")
    for status in figure_checks(args.figures_dir):
        lines.append(f"- {status}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
