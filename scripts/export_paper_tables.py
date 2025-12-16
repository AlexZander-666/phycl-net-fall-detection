#!/usr/bin/env python3
"""Export paper-ready tables from analysis CSVs (no retraining)."""
from __future__ import annotations

import argparse
import csv
import math
import pathlib
import statistics
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export paper tables from logs/analysis outputs.")
    parser.add_argument(
        "--analysis-dir",
        type=pathlib.Path,
        default=pathlib.Path("logs/analysis"),
        help="Directory containing metrics_summary.csv, confusion_metrics.csv, significance.csv.",
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("docs/tables"),
        help="Where to write paper tables.",
    )
    parser.add_argument(
        "--with-tex",
        action="store_true",
        help="Also emit LaTeX tabular versions alongside CSVs.",
    )
    parser.add_argument(
        "--clip-bounded",
        dest="clip_bounded",
        action="store_true",
        default=True,
        help="Clip bounded metrics and confidence intervals to [0, 1] (default: on).",
    )
    parser.add_argument(
        "--no-clip-bounded",
        dest="clip_bounded",
        action="store_false",
        help="Disable clipping of bounded metrics.",
    )
    return parser.parse_args(argv)


def safe_float(val: object) -> Optional[float]:
    try:
        if val is None:
            return None
        if isinstance(val, str) and val.strip() == "":
            return None
        result = float(val)
        if math.isnan(result):
            return None
        return result
    except Exception:
        return None


def mean_ci(values: Iterable[Optional[float]]) -> Tuple[float, float, float]:
    cleaned = [v for v in (safe_float(v) for v in values) if v is not None and math.isfinite(v)]
    if not cleaned:
        return 0.0, 0.0, 0.0
    mean_val = statistics.mean(cleaned)
    if len(cleaned) > 1:
        std_val = statistics.stdev(cleaned)
        se_val = std_val / math.sqrt(len(cleaned))
        ci_half = 1.96 * se_val
    else:
        std_val = 0.0
        ci_half = 0.0
    return mean_val, mean_val - ci_half, mean_val + ci_half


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


def aggregate_params(param_rows: List[Dict[str, str]], base_dir: pathlib.Path) -> Dict[str, float]:
    grouped: Dict[str, List[float]] = {}
    for row in param_rows:
        run_dir = row.get("run_dir") or pathlib.Path(row.get("ckpt", "")).parent
        norm_dir = normalize_run_dir(str(run_dir), base_dir)
        count = safe_float(row.get("param_count"))
        if norm_dir and count is not None:
            grouped.setdefault(norm_dir, []).append(count)
    return {run_dir: statistics.median(vals) / 1e6 for run_dir, vals in grouped.items() if vals}


def clip_bounded_values(rows: List[Dict[str, object]], keys: Sequence[str]) -> None:
    for row in rows:
        for key in keys:
            if key not in row:
                continue
            val = safe_float(row.get(key))
            if val is None:
                continue
            row[key] = max(0.0, min(1.0, val))


def read_csv(path: pathlib.Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv_with_header(path: pathlib.Path, comment_lines: Sequence[str], fieldnames: Sequence[str], rows: List[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        for line in comment_lines:
            handle.write(f"# {line}\n")
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_tex(path: pathlib.Path, comment_lines: Sequence[str], headers: Sequence[Tuple[str, str]], rows: List[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for line in comment_lines:
            handle.write(f"% {line}\n")
        handle.write("\\begin{tabular}{" + "l" + "c" * (len(headers) - 1) + "}\n")
        handle.write("\\toprule\n")
        handle.write(" & ".join(header for _, header in headers) + " \\\\\n")
        handle.write("\\midrule\n")
        for row in rows:
            cells = []
            for key, _ in headers:
                val = row.get(key, "")
                if val is None:
                    cells.append("")
                elif isinstance(val, float):
                    fmt = "{:.3f}" if key == "params_m" else "{:.4f}"
                    cells.append(fmt.format(val))
                else:
                    cells.append(str(val))
            handle.write(" & ".join(cells) + " \\\\\n")
        handle.write("\\bottomrule\n")
        handle.write("\\end{tabular}\n")


def build_main_table(
    metrics_rows: List[Dict[str, str]], param_map: Dict[str, float], base_dir: pathlib.Path
) -> Tuple[List[Dict[str, object]], List[str]]:
    table_rows: List[Dict[str, object]] = []
    run_order: List[str] = []
    for row in metrics_rows:
        run_name = row.get("run")
        if not run_name:
            continue
        run_order.append(run_name)
        norm_dir = normalize_run_dir(row.get("run_dir"), base_dir)
        output: Dict[str, object] = {"run": run_name, "run_dir": norm_dir}
        for metric in ("accuracy", "macro_f1", "sensitivity", "specificity", "roc_auc", "pr_auc"):
            output[f"{metric}_mean"] = safe_float(row.get(f"{metric}_mean"))
            output[f"{metric}_ci_lower"] = safe_float(row.get(f"{metric}_ci_lower"))
            output[f"{metric}_ci_upper"] = safe_float(row.get(f"{metric}_ci_upper"))
        if norm_dir and norm_dir in param_map:
            output["params_m"] = round(param_map[norm_dir], 3)
        table_rows.append(output)
    return table_rows, run_order


def build_safety_table(confusion_rows: List[Dict[str, str]]) -> List[Dict[str, object]]:
    grouped: Dict[str, List[Dict[str, str]]] = {}
    for row in confusion_rows:
        run = row.get("run")
        if not run:
            continue
        grouped.setdefault(run, []).append(row)

    safety_rows: List[Dict[str, object]] = []
    metric_map = {
        "pr_auc": "pr_auc_recalc",
        "tpr_at_fpr1": "tpr_at_fpr1",
        "tpr_at_fpr5": "tpr_at_fpr5",
        "fpr_at_tpr95": "fpr_at_tpr95",
        "fpr_at_tpr99": "fpr_at_tpr99",
    }

    for run, items in grouped.items():
        output: Dict[str, object] = {"run": run, "n_seeds": len(items)}
        for target, source in metric_map.items():
            mean_val, ci_low, ci_up = mean_ci([item.get(source) for item in items])
            output[f"{target}_mean"] = mean_val
            output[f"{target}_ci_lower"] = ci_low
            output[f"{target}_ci_upper"] = ci_up
        safety_rows.append(output)
    safety_rows.sort(key=lambda r: r["run"])
    return safety_rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    metrics_summary_path = args.analysis_dir / "metrics_summary.csv"
    confusion_path = args.analysis_dir / "confusion_metrics.csv"
    significance_path = args.analysis_dir / "significance.csv"
    params_path = args.analysis_dir / "param_counts.csv"
    base_dir = pathlib.Path.cwd()

    metrics_rows = read_csv(metrics_summary_path)
    confusion_rows = read_csv(confusion_path)
    _ = read_csv(significance_path)  # Loaded to ensure availability; not aggregated directly here.

    param_map = aggregate_params(read_csv(params_path), base_dir) if params_path.exists() else {}
    main_table, run_order = build_main_table(metrics_rows, param_map, base_dir)
    safety_table = build_safety_table(confusion_rows)

    main_fields = [
        "run",
        "params_m",
        "accuracy_mean",
        "accuracy_ci_lower",
        "accuracy_ci_upper",
        "macro_f1_mean",
        "macro_f1_ci_lower",
        "macro_f1_ci_upper",
        "sensitivity_mean",
        "sensitivity_ci_lower",
        "sensitivity_ci_upper",
        "specificity_mean",
        "specificity_ci_lower",
        "specificity_ci_upper",
        "roc_auc_mean",
        "roc_auc_ci_lower",
        "roc_auc_ci_upper",
        "pr_auc_mean",
        "pr_auc_ci_lower",
        "pr_auc_ci_upper",
    ]
    safety_fields = [
        "run",
        "n_seeds",
        "pr_auc_mean",
        "pr_auc_ci_lower",
        "pr_auc_ci_upper",
        "tpr_at_fpr1_mean",
        "tpr_at_fpr1_ci_lower",
        "tpr_at_fpr1_ci_upper",
        "tpr_at_fpr5_mean",
        "tpr_at_fpr5_ci_lower",
        "tpr_at_fpr5_ci_upper",
        "fpr_at_tpr95_mean",
        "fpr_at_tpr95_ci_lower",
        "fpr_at_tpr95_ci_upper",
        "fpr_at_tpr99_mean",
        "fpr_at_tpr99_ci_lower",
        "fpr_at_tpr99_ci_upper",
    ]

    if args.clip_bounded:
        main_clip_keys = [k for k in main_fields if k not in ("run", "params_m")]
        safety_clip_keys = [k for k in safety_fields if k not in ("run", "n_seeds")]
        clip_bounded_values(main_table, main_clip_keys)
        clip_bounded_values(safety_table, safety_clip_keys)

    write_csv_with_header(
        args.out_dir / "paper_main_table.csv",
        [
            "Source: logs/analysis/metrics_summary.csv (columns: *_mean, *_ci_lower, *_ci_upper) + params from logs/analysis/param_counts.csv",
            "Generated by scripts/export_paper_tables.py",
        ],
        main_fields,
        main_table,
    )
    write_csv_with_header(
        args.out_dir / "paper_safety_table.csv",
        [
            "Source: logs/analysis/confusion_metrics.csv (columns: pr_auc_recalc, tpr_at_fpr1, tpr_at_fpr5, fpr_at_tpr95, fpr_at_tpr99)",
            "Generated by scripts/export_paper_tables.py",
        ],
        safety_fields,
        safety_table,
    )

    if args.with_tex:
        label_overrides = {"params_m": "Params (M)"}
        main_headers = [(field, label_overrides.get(field, field.replace("_", " ").title())) for field in main_fields]
        safety_headers = [(field, field.replace("_", " ").title()) for field in safety_fields]
        write_tex(
            args.out_dir / "paper_main_table.tex",
            ["Source: metrics_summary.csv"],
            main_headers,
            main_table,
        )
        write_tex(
            args.out_dir / "paper_safety_table.tex",
            ["Source: confusion_metrics.csv"],
            safety_headers,
            safety_table,
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
