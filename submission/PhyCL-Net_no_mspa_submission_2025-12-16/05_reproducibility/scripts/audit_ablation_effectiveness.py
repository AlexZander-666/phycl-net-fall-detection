#!/usr/bin/env python3
"""Audit whether ablation configs actually took effect without retraining."""
from __future__ import annotations

import argparse
import ast
import csv
import json
import logging
import pathlib
import re
from typing import Dict, List, Optional, Tuple

import yaml


class IgnoreUnknownLoader(yaml.SafeLoader):
    """YAML loader that ignores unknown tags (e.g., TorchVersion)."""


def _ignore_unknown(loader: IgnoreUnknownLoader, tag_suffix: str, node: yaml.Node):
    return loader.construct_object(node)


IgnoreUnknownLoader.add_multi_constructor("!", _ignore_unknown)


def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit ablation effectiveness using existing outputs only.")
    parser.add_argument(
        "--outputs-root",
        type=pathlib.Path,
        default=pathlib.Path("大创/outputs"),
        help="Root directory containing experiment outputs.",
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("logs/analysis"),
        help="Directory to write audit artifacts.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any expected ablation is not effective.",
    )
    return parser.parse_args(argv)


def read_experiment_config(path: pathlib.Path) -> Optional[dict]:
    if not path.exists():
        return None
    try:
        return yaml.load(path.read_text(encoding="utf-8"), Loader=IgnoreUnknownLoader)
    except Exception:
        return None


def parse_optimized_config(log_path: pathlib.Path) -> Optional[dict]:
    if not log_path.exists():
        return None
    pattern = re.compile(r"Optimized Config:\s*(\{.*\})")
    match = None
    try:
        for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
            candidate = pattern.search(line)
            if candidate:
                match = candidate
        if not match:
            return None
        return ast.literal_eval(match.group(1))
    except Exception:
        logging.warning(f"Failed to parse Optimized Config in {log_path}")
        return None


def infer_expected(run_name: str) -> Tuple[Optional[Dict[str, bool]], Optional[bool], str]:
    name = run_name.lower()
    expected_ablation: Optional[Dict[str, bool]] = None
    expected_use_tfcl: Optional[bool] = None
    expected_label = ""
    if "ablation_no_mspa" in name:
        expected_ablation = {"mspa": False, "dks": True, "faa": True, "tfcl": True, "center": True}
        expected_label = "mspa=False"
    elif "ablation_no_dks" in name:
        expected_ablation = {"mspa": True, "dks": False, "faa": True, "tfcl": True, "center": True}
        expected_label = "dks=False"
    elif "ablation_no_faa" in name:
        expected_ablation = {"mspa": True, "dks": True, "faa": False, "tfcl": True, "center": True}
        expected_label = "faa=False"
    elif "ablation_no_tfcl" in name:
        expected_ablation = {"mspa": True, "dks": True, "faa": True, "tfcl": False, "center": True}
        expected_use_tfcl = False
        expected_label = "tfcl=False/use_tfcl=False"
    elif "ablation_no_center" in name:
        expected_ablation = {"mspa": True, "dks": True, "faa": True, "tfcl": True, "center": False}
        expected_label = "center=False"
    elif "ablation_time_only" in name:
        expected_ablation = {"mspa": False, "dks": True, "faa": False, "tfcl": False, "center": False}
        expected_label = "time_only"
    elif "ablation_freq_only" in name:
        expected_ablation = {"mspa": True, "dks": False, "faa": False, "tfcl": False, "center": False}
        expected_label = "freq_only"
    return expected_ablation, expected_use_tfcl, expected_label


def extract_seed(path: pathlib.Path) -> Optional[int]:
    match = re.search(r"seed(\d+)", path.name)
    return int(match.group(1)) if match else None


def collect_seed_fold_info(run_dir: pathlib.Path) -> Tuple[str, str, List[str]]:
    reasons: List[str] = []
    seeds_loso, seeds_split = set(), set()
    loso_desc, split_desc = [], []

    for loso_path in sorted(run_dir.glob("loso_results_seed*.json")):
        seed = extract_seed(loso_path)
        if seed is None:
            continue
        seeds_loso.add(seed)
        try:
            payload = json.loads(loso_path.read_text(encoding="utf-8"))
            folds = payload.get("folds") or []
            loso_desc.append(f"seed{seed}={len(folds)}")
            if len(folds) != 12:
                reasons.append(f"{loso_path.name} has {len(folds)} folds (expected 12)")
            if any(not fold.get("test_subject") for fold in folds):
                reasons.append(f"{loso_path.name} missing test_subject in some folds")
        except Exception:
            reasons.append(f"failed to parse {loso_path.name}")

    for split_path in sorted(run_dir.glob("split_stats_seed*.json")):
        seed = extract_seed(split_path)
        if seed is None:
            continue
        seeds_split.add(seed)
        try:
            payload = json.loads(split_path.read_text(encoding="utf-8"))
            fold_count = len(payload)
            split_desc.append(f"seed{seed}={fold_count}")
            if fold_count != 12:
                reasons.append(f"{split_path.name} has {fold_count} folds (expected 12)")
            for fold_name, block in payload.items():
                for split_name in ("train", "val", "test"):
                    split_block = block.get(split_name, {})
                    subjects = (split_block.get("subject_counts") or {})
                    if not subjects:
                        reasons.append(f"{split_path.name} fold {fold_name} missing subjects for {split_name}")
        except Exception:
            reasons.append(f"failed to parse {split_path.name}")

    if seeds_loso and seeds_split and seeds_loso != seeds_split:
        reasons.append("seed mismatch between loso_results and split_stats")
    if not seeds_loso and not seeds_split:
        reasons.append("no loso_results_seed*.json or split_stats_seed*.json found")

    seeds_found = ",".join(str(seed) for seed in sorted(seeds_loso | seeds_split))
    fold_parts = []
    if loso_desc:
        fold_parts.append("loso:" + ";".join(loso_desc))
    if split_desc:
        fold_parts.append("split:" + ";".join(split_desc))
    folds_found = " | ".join(fold_parts)
    return seeds_found, folds_found, reasons


def compare_ablation(expected: Optional[Dict[str, bool]], observed: Optional[dict]) -> List[str]:
    if expected is None:
        return []
    if not isinstance(observed, dict):
        return ["missing ablation dict in optimized config"]
    issues = []
    for key, exp_val in expected.items():
        if key not in observed:
            issues.append(f"ablation[{key}] missing")
            continue
        if bool(observed.get(key)) != bool(exp_val):
            issues.append(f"ablation[{key}]={observed.get(key)} expected {exp_val}")
    return issues


def analyze_run(run_dir: pathlib.Path) -> Dict[str, object]:
    run_name = run_dir.name
    expected_ablation, expected_use_tfcl, expected_label = infer_expected(run_name)
    exp_config = read_experiment_config(run_dir / "experiment_config.yaml") or {}
    intended_ablation = (exp_config.get("args") or {}).get("ablation")
    optimized_cfg = parse_optimized_config(run_dir / "experiment.log") or {}
    observed_ablation = optimized_cfg.get("ablation")
    observed_use_tfcl = optimized_cfg.get("use_tfcl")

    seeds_found, folds_found, seed_reasons = collect_seed_fold_info(run_dir)
    reasons: List[str] = []
    reasons.extend(seed_reasons)
    reasons.extend(compare_ablation(expected_ablation, observed_ablation))
    if expected_use_tfcl is not None:
        if observed_use_tfcl is None:
            reasons.append("use_tfcl missing in optimized config")
        elif bool(observed_use_tfcl) != expected_use_tfcl:
            reasons.append(f"use_tfcl={observed_use_tfcl} expected {expected_use_tfcl}")

    status = "PASS"
    if expected_ablation is None and expected_use_tfcl is None:
        status = "UNKNOWN"
    if reasons:
        status = "FAIL"

    expected_repr_parts = []
    if expected_ablation is not None:
        expected_repr_parts.append(str(expected_ablation))
    if expected_use_tfcl is not None:
        expected_repr_parts.append(f"use_tfcl={expected_use_tfcl}")

    deduped_reasons = sorted(set(reasons))
    return {
        "run_dir": str(run_dir),
        "run_name": run_name,
        "intended_ablation_raw": intended_ablation,
        "observed_ablation_dict": observed_ablation,
        "observed_use_tfcl": observed_use_tfcl,
        "expected_ablation": " | ".join(expected_repr_parts) if expected_repr_parts else "",
        "status": status,
        "reasons": "; ".join(deduped_reasons) if deduped_reasons else "",
        "reasons_list": deduped_reasons,
        "seeds_found": seeds_found,
        "folds_found": folds_found,
        "expected_label": expected_label,
    }


def write_csv(rows: List[Dict[str, object]], path: pathlib.Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_markdown(rows: List[Dict[str, object]], path: pathlib.Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    total = len(rows)
    fails = [row for row in rows if row["status"] == "FAIL"]
    with path.open("w", encoding="utf-8") as handle:
        handle.write("# Ablation audit report\n\n")
        handle.write(f"- Total runs inspected: {total}\n")
        handle.write(f"- PASS: {len([r for r in rows if r['status'] == 'PASS'])}\n")
        handle.write(f"- FAIL: {len(fails)}\n")
        handle.write(f"- UNKNOWN: {len([r for r in rows if r['status'] == 'UNKNOWN'])}\n\n")
        if fails:
            handle.write("## Failing runs\n")
            for row in fails:
                handle.write(f"- **{row['run_name']}** ({row['run_dir']})\n")
                reasons = row.get("reasons_list") or []
                reason_text = row["reasons"] if row["reasons"] else "n/a"
                handle.write(f"  - Reasons: {reason_text}\n")
                actions: List[str] = []
                if any("ablation" in r or "use_tfcl" in r for r in reasons):
                    actions.append("Fix ablation spec parsing (or rerun) before using this result in ablation claims.")
                if any("fold" in r or "seed" in r or "test_subject" in r for r in reasons):
                    actions.append("Verify loso_results/split_stats completeness (12 folds with subjects) or regenerate summaries.")
                if not actions:
                    actions.append("Manual review needed.")
                handle.write(f"  - Suggested actions: {'; '.join(actions)}\n")
                if row["expected_ablation"]:
                    handle.write(f"  - Expected: {row['expected_ablation']}\n")
                if row["observed_ablation_dict"]:
                    handle.write(f"  - Observed: {row['observed_ablation_dict']}\n")
                if row["seeds_found"]:
                    handle.write(f"  - Seeds/Folds: {row['seeds_found']} | {row['folds_found']}\n")
    return None


def main(argv: Optional[List[str]] = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if not args.outputs_root.exists():
        raise SystemExit(f"Outputs root not found: {args.outputs_root}")

    rows: List[Dict[str, object]] = []
    for log_path in args.outputs_root.rglob("experiment.log"):
        run_dir = log_path.parent
        if run_dir == args.outputs_root:
            continue
        if not run_dir.is_dir():
            continue
        row = analyze_run(run_dir)
        rows.append(row)

    rows.sort(key=lambda r: r["run_name"])
    write_csv(rows, args.out_dir / "ablation_audit.csv")
    write_markdown(rows, args.out_dir / "ablation_audit.md")

    if args.strict and any(row["status"] == "FAIL" for row in rows):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
