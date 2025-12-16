import argparse
import csv
import glob
import json
import os
import re
import sys
from typing import Dict, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

EXPECTED_SEEDS = (42, 123)
EXPECTED_SUBJECTS = [
    "SA01",
    "SA02",
    "SA04",
    "SA05",
    "SA06",
    "SA09",
    "SA10",
    "SA11",
    "SA17",
    "SA18",
    "SA19",
    "SA21",
]

DEFAULT_RUNS = {
    "AMSNetV2": "stage1_amsv2_final",
    "InceptionTime": "stage1_inceptiontime_final",
    "TCN": "stage1_tcn_final",
    "Transformer": "stage1_transformer_final",
    "ResNet": "stage1_resnet_final",
    "LSTM": "stage1_lstm_final",
    "No MSPA (fixed)": "rerun_ablation_no_mspa_final",
    "No TFCL (fixed)": "rerun_ablation_no_tfcl_final",
}


def parse_run_overrides(raw: Optional[str]) -> Optional[Dict[str, str]]:
    if not raw:
        return None
    runs: Dict[str, str] = {}
    for item in raw.split(","):
        if not item.strip():
            continue
        if "=" not in item:
            raise ValueError(f"Invalid run override '{item}'. Use Display=folder.")
        name, folder = item.split("=", 1)
        runs[name.strip()] = folder.strip()
    return runs


def load_split_subjects(path: str) -> Set[str]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    subjects: Set[str] = set()
    if isinstance(data, dict):
        for key in data.keys():
            if not isinstance(key, str):
                continue
            if key.startswith("loso_"):
                subjects.add(key.split("loso_", 1)[1])
            elif key.startswith("SA"):
                subjects.add(key.split("_")[-1])
    return subjects


def extract_subject_from_errors(path: str) -> Optional[str]:
    base = os.path.basename(path)
    m = re.match(r"errors_seed\d+_loso_(.+)\.csv", base)
    return m.group(1) if m else None


def validate_errors_file(path: str) -> Tuple[bool, List[str]]:
    reasons: List[str] = []
    try:
        df = pd.read_csv(path)
    except Exception as e:  # pragma: no cover - defensive
        return False, [f"read_error:{e}"]

    if "y_true" not in df.columns:
        reasons.append("missing_y_true")
    prob_col = next((c for c in ("prob_fall", "y_pred_prob") if c in df.columns), None)
    if prob_col is None:
        reasons.append("missing_prob_col(prob_fall|y_pred_prob)")
    if reasons:
        return False, reasons

    y_true = df["y_true"]
    unique = set(pd.unique(y_true.dropna()).tolist())
    if not unique.issubset({0, 1}):
        reasons.append(f"invalid_y_true_values:{sorted(unique)}")

    prob = pd.to_numeric(df[prob_col], errors="coerce")
    if prob.isna().any():
        reasons.append("probabilities_contain_nan_or_non_numeric")
    finite_mask = np.isfinite(prob.to_numpy())
    if not finite_mask.all():
        reasons.append("probabilities_not_finite")
    if ((prob < 0) | (prob > 1)).any():
        reasons.append("probabilities_out_of_[0,1]")

    if "index" in df.columns:
        try:
            pd.to_numeric(df["index"])
        except Exception:
            reasons.append("index_column_not_numeric_sortable")

    return len(reasons) == 0, reasons


def validate_run(run_name: str, run_dir: str) -> Tuple[str, List[str], List[str]]:
    reasons: List[str] = []
    missing: List[str] = []
    if not os.path.isdir(run_dir):
        return "FAIL", [f"run_dir_missing:{run_dir}"], [run_dir]

    for seed in EXPECTED_SEEDS:
        seed_tag = f"seed{seed}"
        split_path = os.path.join(run_dir, f"split_stats_seed{seed}.json")
        if not os.path.isfile(split_path):
            reasons.append(f"{seed_tag}:missing_split_stats")
            missing.append(os.path.basename(split_path))
        else:
            try:
                split_subjects = load_split_subjects(split_path)
                if len(split_subjects) != len(EXPECTED_SUBJECTS):
                    reasons.append(f"{seed_tag}:split_stats_folds={len(split_subjects)}!=12")
                if split_subjects != set(EXPECTED_SUBJECTS):
                    missing_subs = sorted(set(EXPECTED_SUBJECTS) - split_subjects)
                    extra_subs = sorted(split_subjects - set(EXPECTED_SUBJECTS))
                    reasons.append(
                        f"{seed_tag}:split_subjects_mismatch missing={missing_subs} extra={extra_subs}"
                    )
            except Exception as e:
                reasons.append(f"{seed_tag}:split_stats_parse_error:{e}")

        error_files = glob.glob(os.path.join(run_dir, f"errors_seed{seed}_loso_*.csv"))
        error_subjects = {s for s in (extract_subject_from_errors(p) for p in error_files) if s}
        if len(error_subjects) != len(EXPECTED_SUBJECTS):
            reasons.append(f"{seed_tag}:errors_folds={len(error_subjects)}!=12")
        if error_subjects != set(EXPECTED_SUBJECTS):
            missing_subs = sorted(set(EXPECTED_SUBJECTS) - error_subjects)
            extra_subs = sorted(error_subjects - set(EXPECTED_SUBJECTS))
            if missing_subs or extra_subs:
                reasons.append(f"{seed_tag}:errors_subjects_mismatch missing={missing_subs} extra={extra_subs}")

        for subj in EXPECTED_SUBJECTS:
            err_path = os.path.join(run_dir, f"errors_seed{seed}_loso_{subj}.csv")
            if not os.path.isfile(err_path):
                reasons.append(f"{seed_tag}:{subj}:missing_errors_csv")
                missing.append(os.path.basename(err_path))
                continue
            ok, errs = validate_errors_file(err_path)
            if not ok:
                reasons.append(f"{seed_tag}:{subj}:" + "|".join(errs))

    status = "PASS" if not reasons else "FAIL"
    return status, reasons, missing


def main():
    parser = argparse.ArgumentParser(
        description="Check LOSO run completeness for paper-eligible runs (CSV-based, no JSON probabilities)."
    )
    parser.add_argument(
        "--outputs-root",
        default="大创/outputs",
        help="Root directory containing experiment outputs.",
    )
    parser.add_argument(
        "--out-dir",
        default="logs/analysis",
        help="Directory to write run_completeness.csv",
    )
    parser.add_argument(
        "--runs",
        default=None,
        help="Optional comma-separated overrides like 'Name=folder,Another=path/to/run'. "
        "By default uses paper run list.",
    )
    args = parser.parse_args()

    run_map = parse_run_overrides(args.runs) or DEFAULT_RUNS
    os.makedirs(args.out_dir, exist_ok=True)

    rows: List[Dict[str, str]] = []
    failures = 0
    for run_name, folder in run_map.items():
        run_dir = folder if os.path.isabs(folder) else os.path.join(args.outputs_root, folder)
        status, reasons, missing = validate_run(run_name, run_dir)
        if status != "PASS":
            failures += 1
        reason_text = ";".join(reasons)
        missing_text = ";".join(missing)
        print(f"[{status}] {run_name} -> {run_dir}")
        if reasons:
            print(f"  reasons: {reason_text}")
        rows.append(
            {
                "run_name": run_name,
                "run_dir": run_dir,
                "status": status,
                "reasons": reason_text,
                "missing_artifacts": missing_text,
            }
        )

    out_csv = os.path.join(args.out_dir, "run_completeness.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["run_name", "run_dir", "status", "reasons", "missing_artifacts"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {out_csv}")

    if failures:
        sys.exit(1)


if __name__ == "__main__":
    main()
