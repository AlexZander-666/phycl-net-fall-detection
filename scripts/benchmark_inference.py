#!/usr/bin/env python3
"""Benchmark inference latency for AMSNetV2 variants (no retraining)."""
from __future__ import annotations

import argparse
import csv
import pathlib
import platform
import sys
import time
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch

from generate_error_figures import _channels_from_mode, _torch_load, build_amsv2_from_config, load_run_config

DEFAULT_EXPERIMENTS: Dict[str, str] = {
    "AMSNetV2": "stage1_amsv2_final",
    "No MSPA (fixed)": "rerun_ablation_no_mspa_final",
    "No TFCL (fixed)": "rerun_ablation_no_tfcl_final",
}


def parse_batches(raw: str) -> List[int]:
    return [int(x) for x in raw.split(",") if x.strip()]


def parse_ckpt_selector(raw: str) -> Tuple[int, str]:
    if ":" not in raw:
        raise ValueError("ckpt selector must look like seed42:SA01")
    seed_str, subject = raw.split(":", 1)
    seed = int(seed_str.replace("seed", ""))
    return seed, subject


def build_input(batch: int, channels: int, window_size: int, device: torch.device) -> torch.Tensor:
    return torch.randn(batch, channels, window_size, device=device)


def load_state_dict(model: torch.nn.Module, ckpt: pathlib.Path, device: torch.device) -> None:
    state = _torch_load(ckpt, device)
    state_dict = None
    if isinstance(state, dict):
        if "state_dict" in state:
            state_dict = state["state_dict"]
        elif "model_state_dict" in state:
            state_dict = state["model_state_dict"]
        elif "model_state" in state:
            state_dict = state["model_state"]
        else:
            filtered = {k: v for k, v in state.items() if hasattr(v, "numel")}
            if filtered:
                state_dict = filtered
    if state_dict is None:
        raise RuntimeError(f"Unsupported checkpoint format for {ckpt}")
    model.load_state_dict(state_dict, strict=False)


def assert_param_budget(run: str, param_count: int) -> None:
    if "No MSPA" in run:
        assert param_count < 1_100_000, f"[{run}] param_count={param_count} exceeds 1.1M budget"
    else:
        assert param_count > 1_600_000, f"[{run}] param_count={param_count} expected >1.6M"


def benchmark_model(
    model: torch.nn.Module, batches: List[int], warmup: int, iters: int, channels: int, window_size: int, device: torch.device
) -> List[Dict[str, float]]:
    results: List[Dict[str, float]] = []
    model.eval()
    for batch in batches:
        x = build_input(batch, channels, window_size, device)
        with torch.no_grad():
            for _ in range(warmup):
                _ = model(x)
        latencies: List[float] = []
        with torch.no_grad():
            for _ in range(iters):
                start = time.perf_counter()
                _ = model(x)
                latencies.append((time.perf_counter() - start) * 1000.0)
        if latencies:
            lat_arr = np.array(latencies)
            results.append(
                {
                    "batch": batch,
                    "latency_ms_p50": float(np.percentile(lat_arr, 50)),
                    "latency_ms_p95": float(np.percentile(lat_arr, 95)),
                }
            )
    return results


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark inference for AMSNetV2 variants.")
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path("大创/outputs"), help="Outputs root containing run folders.")
    parser.add_argument(
        "--experiments",
        type=str,
        default="AMSNetV2=stage1_amsv2_final,No MSPA (fixed)=rerun_ablation_no_mspa_final,No TFCL (fixed)=rerun_ablation_no_tfcl_final",
        help="Comma separated mapping Display=folder",
    )
    parser.add_argument("--device", default="cpu", choices=("cpu", "cuda"), help="Benchmark device (cuda only if available).")
    parser.add_argument("--batches", default="1,32", help="Comma separated batch sizes.")
    parser.add_argument("--warmup", type=int, default=50, help="Warmup iterations.")
    parser.add_argument("--iters", type=int, default=200, help="Measurement iterations.")
    parser.add_argument("--ckpt", default="seed42:SA01", help="Checkpoint selector seedXX:SUBJECT (uses ckpt_best_seedXX_loso_SUBJECT.pth).")
    parser.add_argument("--out", type=pathlib.Path, default=pathlib.Path("logs/analysis/inference_benchmark.csv"))
    args = parser.parse_args(argv)

    repo_root = pathlib.Path(__file__).resolve().parents[1]
    big_project_root = repo_root / "大创"
    sys.path.insert(0, str(big_project_root))

    exp_map: Dict[str, str] = {}
    for item in args.experiments.split(","):
        if not item.strip():
            continue
        if "=" in item:
            name, folder = item.split("=", 1)
        else:
            name, folder = item, item
        exp_map[name.strip()] = folder.strip()

    batches = parse_batches(args.batches)
    seed_sel, subject_sel = parse_ckpt_selector(args.ckpt)
    device = torch.device(args.device if args.device == "cpu" or torch.cuda.is_available() else "cpu")

    rows: List[Dict[str, object]] = []

    for run_name, folder in exp_map.items():
        run_dir = pathlib.Path(folder)
        if not run_dir.is_absolute():
            run_dir = args.root / run_dir
        if not run_dir.exists():
            continue
        cfg = load_run_config(run_dir)
        model = build_amsv2_from_config(cfg).to(device)
        ckpt_path = run_dir / f"ckpt_best_seed{seed_sel}_loso_{subject_sel}.pth"
        if not ckpt_path.exists():
            raise SystemExit(f"Missing checkpoint for benchmarking: {ckpt_path}")
        load_state_dict(model, ckpt_path, device)

        param_count = sum(p.numel() for p in model.parameters())
        assert_param_budget(run_name, param_count)
        channels = _channels_from_mode(str(cfg.get("channels_used", "accel3")))
        window_size = int(cfg.get("window_size", 512))

        bench_rows = benchmark_model(model, batches, args.warmup, args.iters, channels, window_size, device)
        for res in bench_rows:
            rows.append(
                {
                    "run": run_name,
                    "device": device.type,
                    "batch": res["batch"],
                    "warmup": args.warmup,
                    "iters": args.iters,
                    "latency_ms_p50": res["latency_ms_p50"],
                    "latency_ms_p95": res["latency_ms_p95"],
                    "torch_version": torch.__version__,
                    "python_version": sys.version.split()[0],
                    "platform": platform.platform(),
                }
            )
        print(f"[benchmark] {run_name} params={param_count/1e6:.3f}M verified.")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "run",
                "device",
                "batch",
                "warmup",
                "iters",
                "latency_ms_p50",
                "latency_ms_p95",
                "torch_version",
                "python_version",
                "platform",
            ],
        )
        writer.writeheader()
        writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
