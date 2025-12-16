#!/usr/bin/env python3
"""Extract training-time and configuration summaries from experiment.log.

This script supports docs/3.md (issue H: training cost).
It parses existing run artifacts under `大创/outputs/<run>/experiment.log` and
emits two CSVs:
- `training_time_by_seed.csv`: per run/seed wall-clock duration.
- `training_time_by_fold.csv`: per run/seed/fold duration derived from epoch logs.

No retraining is performed.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import pathlib
import re
import ast
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import yaml


DEFAULT_RUNS: Dict[str, str] = {
    "AMSNetV2": "stage1_amsv2_final",
    "InceptionTime": "stage1_inceptiontime_final",
    "TCN": "stage1_tcn_final",
    "Transformer": "stage1_transformer_final",
    "ResNet": "stage1_resnet_final",
    "LSTM": "stage1_lstm_final",
    "Time-only": "ablation_time_only",
    "No MSPA": "ablation_no_mspa",
    "No FAA": "ablation_no_faa",
    "No DKS": "ablation_no_dks",
    "No TFCL": "ablation_no_tfcl",
    "Frequency-only": "ablation_freq_only",
}

TS_RE = re.compile(r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}) - ")
SEED_SET_RE = re.compile(r" - INFO - Seed set to (?P<seed>\d+) ")
SAVE_RESULTS_RE = re.compile(r" - INFO - Saved LOSO fold results to .*loso_results_seed(?P<seed>\d+)\.json")
EPOCH_RE = re.compile(r" - INFO - \[(?P<fold>loso_[A-Z0-9]+)\] Seed (?P<seed>\d+) \| Ep (?P<ep>\d+):")
OPT_CONFIG_RE = re.compile(r"Optimized Config:\s*(\{.*\})")


def parse_ts(line: str) -> Optional[dt.datetime]:
    m = TS_RE.match(line)
    if not m:
        return None
    return dt.datetime.strptime(m.group("ts"), "%Y-%m-%d %H:%M:%S,%f")


def read_text(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def _ignore_unknown_yaml() -> type:
    class IgnoreUnknownLoader(yaml.SafeLoader):
        pass

    def _unknown(loader: yaml.SafeLoader, tag_suffix: str, node: yaml.Node):  # type: ignore[override]
        if isinstance(node, yaml.MappingNode):
            return loader.construct_mapping(node)
        if isinstance(node, yaml.SequenceNode):
            return loader.construct_sequence(node)
        return loader.construct_scalar(node)

    IgnoreUnknownLoader.add_multi_constructor("", _unknown)
    return IgnoreUnknownLoader


def _load_config_from_log(run_dir: pathlib.Path) -> Optional[dict]:
    log_path = run_dir / "experiment.log"
    if not log_path.exists():
        return None
    for line in reversed(read_text(log_path).splitlines()):
        m = OPT_CONFIG_RE.search(line)
        if not m:
            continue
        try:
            cfg = ast.literal_eval(m.group(1))
            if isinstance(cfg, dict):
                return cfg.get("args", cfg)
        except Exception:
            continue
    return None


def _load_config_from_yaml(run_dir: pathlib.Path) -> Optional[dict]:
    cfg_path = run_dir / "experiment_config.yaml"
    if not cfg_path.exists():
        return None
    try:
        raw = yaml.load(cfg_path.read_text(encoding="utf-8"), Loader=_ignore_unknown_yaml())
    except Exception:
        return None
    if isinstance(raw, dict):
        return raw.get("args", raw)
    return None


def load_run_config(run_dir: pathlib.Path) -> dict:
    cfg = _load_config_from_log(run_dir)
    if cfg:
        return cfg
    cfg = _load_config_from_yaml(run_dir)
    if cfg:
        return cfg
    return {}


def write_csv(rows: Sequence[dict], path: pathlib.Path) -> None:
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def summarize_run(run_name: str, run_dir: pathlib.Path) -> Tuple[List[dict], List[dict]]:
    cfg = load_run_config(run_dir)
    log_path = run_dir / "experiment.log"
    if not log_path.exists():
        return [], []
    text = read_text(log_path)
    lines = text.splitlines()

    seed_start: Dict[int, dt.datetime] = {}
    seed_end: Dict[int, dt.datetime] = {}
    fold_epochs: Dict[Tuple[int, str], List[Tuple[int, dt.datetime]]] = {}

    for line in lines:
        ts = parse_ts(line)
        if ts is None:
            continue

        m_seed = SEED_SET_RE.search(line)
        if m_seed:
            seed = int(m_seed.group("seed"))
            seed_start.setdefault(seed, ts)

        m_save = SAVE_RESULTS_RE.search(line)
        if m_save:
            seed = int(m_save.group("seed"))
            seed_end[seed] = ts

        m_ep = EPOCH_RE.search(line)
        if m_ep:
            seed = int(m_ep.group("seed"))
            fold = m_ep.group("fold")
            ep = int(m_ep.group("ep"))
            fold_epochs.setdefault((seed, fold), []).append((ep, ts))

    seed_rows: List[dict] = []
    for seed in sorted(set(seed_start) | set(seed_end) | {k[0] for k in fold_epochs}):
        start = seed_start.get(seed)
        end = seed_end.get(seed)
        if start is None or end is None:
            # Fallback: use first/last epoch timestamp for that seed.
            seed_eps = [ts for (s, _), eps in fold_epochs.items() if s == seed for _, ts in eps]
            if seed_eps:
                start = start or min(seed_eps)
                end = end or max(seed_eps)
        duration_s = (end - start).total_seconds() if start and end else None
        seed_rows.append(
            {
                "run": run_name,
                "run_dir": str(run_dir),
                "seed": seed,
                "seed_start": start.isoformat(sep=" ") if start else "",
                "seed_end": end.isoformat(sep=" ") if end else "",
                "seed_duration_seconds": round(duration_s, 3) if duration_s is not None else "",
                "model": cfg.get("model", ""),
                "batch_size": cfg.get("batch_size", ""),
                "epochs_cfg": cfg.get("epochs", ""),
                "window_size": cfg.get("window_size", ""),
                "stride": cfg.get("stride", ""),
                "num_workers": cfg.get("num_workers", ""),
                "amp": cfg.get("amp", ""),
                "weighted_loss": cfg.get("weighted_loss", ""),
            }
        )

    fold_rows: List[dict] = []
    for (seed, fold), eps in sorted(fold_epochs.items(), key=lambda item: (item[0][0], item[0][1])):
        eps_sorted = sorted(eps, key=lambda it: it[0])
        first_ts = eps_sorted[0][1]
        last_ts = eps_sorted[-1][1]
        epoch_count = len({ep for ep, _ in eps_sorted})
        duration_s = (last_ts - first_ts).total_seconds() if epoch_count > 1 else 0.0
        mean_epoch_s = duration_s / max(epoch_count - 1, 1)
        fold_rows.append(
            {
                "run": run_name,
                "run_dir": str(run_dir),
                "seed": seed,
                "fold": fold,
                "epoch_count": epoch_count,
                "first_epoch": first_ts.isoformat(sep=" "),
                "last_epoch": last_ts.isoformat(sep=" "),
                "duration_seconds": round(duration_s, 3),
                "mean_epoch_seconds": round(mean_epoch_s, 3),
            }
        )

    return seed_rows, fold_rows


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Summarize training time from experiment.log files.")
    parser.add_argument(
        "--outputs-root",
        type=pathlib.Path,
        default=pathlib.Path("大创/outputs"),
        help="Root directory containing run subfolders with experiment.log.",
    )
    parser.add_argument(
        "--runs",
        type=str,
        default="AMSNetV2,Time-only,No TFCL,InceptionTime,Frequency-only",
        help="Comma separated run names (keys in DEFAULT_RUNS).",
    )
    parser.add_argument(
        "--out-dir",
        type=pathlib.Path,
        default=pathlib.Path("logs/analysis"),
        help="Directory to write CSV summaries.",
    )
    args = parser.parse_args(argv)

    run_names = [name.strip() for name in args.runs.split(",") if name.strip()]
    seed_rows_all: List[dict] = []
    fold_rows_all: List[dict] = []

    for run_name in run_names:
        if run_name not in DEFAULT_RUNS:
            raise SystemExit(f"Unknown run '{run_name}'. Known: {', '.join(sorted(DEFAULT_RUNS.keys()))}")
        run_dir = args.outputs_root / DEFAULT_RUNS[run_name]
        seed_rows, fold_rows = summarize_run(run_name, run_dir)
        seed_rows_all.extend(seed_rows)
        fold_rows_all.extend(fold_rows)

    write_csv(seed_rows_all, args.out_dir / "training_time_by_seed.csv")
    write_csv(fold_rows_all, args.out_dir / "training_time_by_fold.csv")
    print(f"[extract_training_time] wrote -> {args.out_dir / 'training_time_by_seed.csv'}")
    print(f"[extract_training_time] wrote -> {args.out_dir / 'training_time_by_fold.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
