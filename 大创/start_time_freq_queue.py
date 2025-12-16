#!/usr/bin/env python3
"""
Launch Time_Only then Freq_Only sequentially once GPU is free.
Checks GPU free memory before each launch to avoid OOM and misordered starts.
"""

import os
import subprocess
import time
import logging
from typing import List, Tuple

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("start_time_freq_queue.log"),
        logging.StreamHandler()
    ],
)

MIN_FREE_MB = 6000  # minimum free GPU memory to start a job
POLL_INTERVAL = 60  # seconds


def get_gpu_free_mb() -> Tuple[int, int]:
    """
    Returns (used_mb, free_mb) for the first GPU.
    """
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=memory.used,memory.free",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode != 0:
            logging.error("nvidia-smi failed: %s", result.stderr.strip())
            return -1, -1
        used_str, free_str = result.stdout.strip().split(", ")
        return int(used_str), int(free_str)
    except Exception as exc:  # pragma: no cover
        logging.error("Error getting GPU memory: %s", exc)
        return -1, -1


def wait_for_free_gpu(min_free_mb: int) -> None:
    """
    Block until GPU free memory >= min_free_mb.
    """
    while True:
        used, free = get_gpu_free_mb()
        if free >= min_free_mb:
            logging.info("GPU free memory %d MB >= %d MB, proceed.", free, min_free_mb)
            return
        logging.info("GPU free memory %d MB < %d MB, waiting %ds...", free, min_free_mb, POLL_INTERVAL)
        time.sleep(POLL_INTERVAL)


def run_job(name: str, cmd: List[str], log_file: str) -> None:
    """
    Launch a training job and block until it exits.
    """
    # ensure output dir exists
    out_dir = None
    for i, arg in enumerate(cmd):
        if arg == "--out-dir" and i + 1 < len(cmd):
            out_dir = cmd[i + 1]
            break
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    logging.info("Starting job %s", name)
    logging.info("Command: %s", " ".join(cmd))
    with open(log_file, "w", encoding="utf-8") as f:
        proc = subprocess.Popen(
            cmd,
            stdout=f,
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_CONSOLE if os.name == "nt" else 0,
        )
        logging.info("%s started (PID %s), logging to %s", name, proc.pid, log_file)
        while True:
            ret = proc.poll()
            if ret is not None:
                logging.info("%s finished with code %s", name, ret)
                return
            time.sleep(30)


def main() -> None:
    jobs = [
        {
            "name": "Time_Only",
            "cmd": [
                "python", "DMC_Net_experiments.py",
                "--dataset", "sisfall",
                "--data-root", "./data",
                "--model", "amsv2",
                "--eval-mode", "loso",
                "--seeds", "42", "123", "456",
                "--epochs", "50",
                "--batch-size", "256",
                "--lr", "0.004",
                "--num-workers", "8",
                "--amp",
                "--weighted-loss",
                "--use-tfcl",
                "--ablation", "freq_only",
                "--out-dir", "./outputs/ablation_time_only",
            ],
            "log_file": "outputs/ablation_time_only.log",
        },
        {
            "name": "Freq_Only",
            "cmd": [
                "python", "DMC_Net_experiments.py",
                "--dataset", "sisfall",
                "--data-root", "./data",
                "--model", "amsv2",
                "--eval-mode", "loso",
                "--seeds", "42", "123", "456",
                "--epochs", "50",
                "--batch-size", "256",
                "--lr", "0.004",
                "--num-workers", "8",
                "--amp",
                "--weighted-loss",
                "--use-tfcl",
                "--ablation", "time_only",
                "--out-dir", "./outputs/ablation_freq_only",
            ],
            "log_file": "outputs/ablation_freq_only.log",
        },
    ]

    for job in jobs:
        wait_for_free_gpu(MIN_FREE_MB)
        run_job(job["name"], job["cmd"], job["log_file"])


if __name__ == "__main__":
    main()
