#!/usr/bin/env python3
"""Offline post-processing (smoothing/hysteresis) using saved errors CSVs."""
from __future__ import annotations

import argparse
import csv
import pathlib
import re
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score, roc_curve

try:
    from check_run_completeness import DEFAULT_RUNS as PAPER_RUNS
except ImportError:
    PAPER_RUNS: Dict[str, str] = {}

ERROR_RE = re.compile(r"errors_seed(?P<seed>\d+)_loso_.*\.csv")
BOUNDED_METRICS = ("roc_auc", "pr_auc", "tpr_at_fpr1", "tpr_at_fpr5", "fpr_at_tpr95", "fpr_at_tpr99")


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Apply post-processing to saved probabilities and rescore.")
    parser.add_argument("--outputs-root", type=pathlib.Path, default=pathlib.Path("大创/outputs"), help="Root containing run folders.")
    parser.add_argument("--runs", type=str, default=None, help="Optional overrides: Name=folder,Another=path")
    parser.add_argument("--out-dir", type=pathlib.Path, default=pathlib.Path("logs/analysis"), help="Where to write postprocess CSVs.")
    parser.add_argument("--ma-window", type=int, default=5, help="Moving average window size.")
    parser.add_argument("--hysteresis-high", type=float, default=0.8, help="High threshold for hysteresis.")
    parser.add_argument("--hysteresis-low", type=float, default=0.4, help="Low threshold for hysteresis.")
    return parser.parse_args(argv)


def parse_run_overrides(raw: Optional[str]) -> Optional[Dict[str, str]]:
    if not raw:
        return None
    runs: Dict[str, str] = {}
    for item in raw.split(","):
        if not item.strip():
            continue
        if "=" not in item:
            raise ValueError(f"Invalid run override '{item}'. Use Name=folder.")
        name, folder = item.split("=", 1)
        runs[name.strip()] = folder.strip()
    return runs


def build_run_paths(outputs_root: pathlib.Path, overrides: Optional[Dict[str, str]]) -> Dict[str, pathlib.Path]:
    run_map = overrides or PAPER_RUNS
    resolved: Dict[str, pathlib.Path] = {}
    for name, rel in run_map.items():
        path = pathlib.Path(rel)
        if not path.is_absolute():
            path = outputs_root / path
        resolved[name] = path
    return resolved


def collect_errors(run_path: pathlib.Path) -> Dict[int, Dict[str, List]]:
    seed_data: Dict[int, Dict[str, List]] = {}
    for err_path in run_path.glob("errors_seed*_loso_*.csv"):
        m = ERROR_RE.match(err_path.name)
        if not m:
            continue
        seed = int(m.group("seed"))
        df = pd.read_csv(err_path)
        prob_col = "prob_fall" if "prob_fall" in df.columns else "y_pred_prob" if "y_pred_prob" in df.columns else None
        if prob_col is None or "y_true" not in df.columns:
            continue
        if "index" in df.columns:
            df = df.sort_values("index")
        y_true = df["y_true"].astype(int).tolist()
        probs = df[prob_col].astype(float).tolist()
        entry = seed_data.setdefault(seed, {"segments": [], "y_true": [], "probs": []})
        entry["segments"].append((y_true, probs))
        entry["y_true"].extend(y_true)
        entry["probs"].extend(probs)
    return seed_data


def tpr_at_fpr(fpr: np.ndarray, tpr: np.ndarray, target: float) -> float:
    mask = fpr <= target
    return float(np.max(tpr[mask])) if mask.any() else 0.0


def fpr_at_tpr(fpr: np.ndarray, tpr: np.ndarray, target: float) -> float:
    mask = tpr >= target
    return float(np.min(fpr[mask])) if mask.any() else 1.0


def compute_metrics(y_true: List[int], probs: List[float]) -> Dict[str, Optional[float]]:
    if not y_true or not probs or len(set(y_true)) < 2:
        return {k: None for k in BOUNDED_METRICS}
    y_true_arr = np.asarray(y_true)
    probs_arr = np.asarray(probs)
    fpr, tpr, _ = roc_curve(y_true_arr, probs_arr)
    precision, recall, _ = precision_recall_curve(y_true_arr, probs_arr)
    metrics = {
        "roc_auc": float(roc_auc_score(y_true_arr, probs_arr)),
        "pr_auc": float(average_precision_score(y_true_arr, probs_arr)),
        "tpr_at_fpr1": tpr_at_fpr(fpr, tpr, 0.01),
        "tpr_at_fpr5": tpr_at_fpr(fpr, tpr, 0.05),
        "fpr_at_tpr95": fpr_at_tpr(fpr, tpr, 0.95),
        "fpr_at_tpr99": fpr_at_tpr(fpr, tpr, 0.99),
    }
    # Ensure bounded metrics stay in [0, 1].
    for key in BOUNDED_METRICS:
        if metrics.get(key) is not None:
            metrics[key] = max(0.0, min(1.0, metrics[key]))
    return metrics


def moving_average(probs: List[float], window: int) -> List[float]:
    series = pd.Series(probs, dtype=float)
    return series.rolling(window=window, min_periods=1, center=True).mean().tolist()


def hysteresis(probs: List[float], high: float, low: float) -> List[float]:
    output: List[float] = []
    state = 0
    for p in probs:
        if state == 0 and p >= high:
            state = 1
        elif state == 1 and p <= low:
            state = 0
        output.append(high if state == 1 else low)
    return output


def evaluate_seed(seed_payload: Dict[str, List], window: int, high: float, low: float) -> Dict[str, Dict[str, Optional[float]]]:
    metrics_map: Dict[str, Dict[str, Optional[float]]] = {}
    y_true_all = seed_payload["y_true"]
    probs_all = seed_payload["probs"]
    metrics_map["original"] = compute_metrics(y_true_all, probs_all)

    # Moving average
    ma_probs: List[float] = []
    ma_truth: List[int] = []
    for y_seg, p_seg in seed_payload["segments"]:
        ma_probs.extend(moving_average(p_seg, window))
        ma_truth.extend(y_seg)
    metrics_map["moving_average"] = compute_metrics(ma_truth, ma_probs)

    # Hysteresis
    hyst_probs: List[float] = []
    hyst_truth: List[int] = []
    for y_seg, p_seg in seed_payload["segments"]:
        hyst_probs.extend(hysteresis(p_seg, high, low))
        hyst_truth.extend(y_seg)
    metrics_map["hysteresis"] = compute_metrics(hyst_truth, hyst_probs)
    return metrics_map


def write_csv(path: pathlib.Path, fieldnames: List[str], rows: List[Dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    overrides = parse_run_overrides(args.runs)
    run_paths = build_run_paths(args.outputs_root, overrides)

    metrics_rows: List[Dict[str, object]] = []
    compare_rows: List[Dict[str, object]] = []

    for run_name, run_path in run_paths.items():
        if not run_path.exists():
            continue
        seed_data = collect_errors(run_path)
        for seed, payload in seed_data.items():
            metrics_map = evaluate_seed(payload, args.ma_window, args.hysteresis_high, args.hysteresis_low)
            base_metrics = metrics_map.get("original") or {}
            for method, mvals in metrics_map.items():
                row = {"run": run_name, "run_dir": str(run_path), "seed": seed, "method": method, "params": ""}
                if method == "moving_average":
                    row["params"] = f"window={args.ma_window}"
                elif method == "hysteresis":
                    row["params"] = f"high={args.hysteresis_high},low={args.hysteresis_low}"
                for key in BOUNDED_METRICS:
                    row[key] = mvals.get(key)
                    if method != "original":
                        compare_rows.append(
                            {
                                "run": run_name,
                                "seed": seed,
                                "method": method,
                                "metric": key,
                                "original": base_metrics.get(key),
                                "postprocess": mvals.get(key),
                                "delta": (mvals.get(key) - base_metrics.get(key)) if base_metrics.get(key) is not None and mvals.get(key) is not None else None,
                            }
                        )
                metrics_rows.append(row)

    write_csv(
        args.out_dir / "postprocess_metrics.csv",
        ["run", "run_dir", "seed", "method", "params", *BOUNDED_METRICS],
        metrics_rows,
    )
    write_csv(
        args.out_dir / "postprocess_compare.csv",
        ["run", "seed", "method", "metric", "original", "postprocess", "delta"],
        compare_rows,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
