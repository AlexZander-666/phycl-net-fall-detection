#!/usr/bin/env python
"""Run the MVP verification pipeline (lint → pytest → simulator) and write a summary."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from datetime import datetime, timezone
import os
import shutil
from pathlib import Path
from typing import List


REPO_ROOT = Path(__file__).resolve().parents[1]
LOGS_DIR = REPO_ROOT / "logs"
SUMMARY_PATH = LOGS_DIR / "summary.json"
ERRORS_PATH = REPO_ROOT / "errors.md"
SIM_METRICS_PATH = LOGS_DIR / "simulator_summary.json"


def format_timestamp() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def append_error(step: str, command: List[str], stdout: str, stderr: str, returncode: int) -> None:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = format_timestamp()
    output_lines: List[str] = []
    if stdout.strip():
        output_lines.append(stdout.strip())
    if stderr.strip():
        output_lines.append(stderr.strip())
    message = "\n  - ".join(output_lines) if output_lines else "Command produced no output."
    entry = [
        f"## {timestamp} | Major | verify_mvp:{step} | Status: Open",
        "",
        f"- Command: `{' '.join(command)}`",
        f"- Return code: {returncode}",
        "- Output:",
        f"  - {message}",
        "",
    ]
    with ERRORS_PATH.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(entry))


def run_step(name: str, command: List[str], summary: dict) -> None:
    prepared_command = command
    if os.name == "nt":
        exe = command[0]
        resolved = shutil.which(exe) or shutil.which(f"{exe}.cmd") or shutil.which(f"{exe}.exe")
        if resolved:
            prepared_command = [resolved, *command[1:]]

    start = time.perf_counter()
    proc = subprocess.run(
        prepared_command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    duration = time.perf_counter() - start
    step_entry = {
        "name": name,
        "command": command,
        "status": "passed" if proc.returncode == 0 else "failed",
        "duration_s": round(duration, 2),
    }
    if proc.stdout:
        step_entry["stdout"] = proc.stdout.strip()
    if proc.stderr:
        step_entry["stderr"] = proc.stderr.strip()
    summary["steps"].append(step_entry)
    if proc.returncode != 0:
        append_error(name, command, proc.stdout, proc.stderr, proc.returncode)
        raise RuntimeError(f"{name} failed with exit code {proc.returncode}")


def verify_mvp() -> None:
    summary = {
        "run_at": format_timestamp(),
        "steps": [],
        "perf_csv": str((LOGS_DIR / "perf.csv").resolve()),
        "simulator_log": str((LOGS_DIR / "latest_simulation.jsonl").resolve()),
    }
    os.environ.setdefault("AGENT_DISABLE_LLM", "1")
    commands = [
        ("markdownlint", ["npx", "markdownlint", "**/*.{md,txt}"]),
        ("pnpm-install", ["pnpm", "install"]),
        ("console-lint", ["pnpm", "--filter", "frontend/console-app", "lint"]),
        ("console-typecheck", ["pnpm", "--filter", "frontend/console-app", "typecheck"]),
        ("console-test", ["pnpm", "--filter", "frontend/console-app", "test"]),
        ("pytest", ["python", "-m", "pytest", "tests", "--maxfail=1"]),
        (
            "simulator",
            [
                "python",
                "scripts/simulate_edge_node.py",
                "--config",
                "configs/rk3588.yml",
                "--duration",
                "60",
                "--gateway",
                "--perf-csv",
                "logs/perf.csv",
                "--metrics",
                str(SIM_METRICS_PATH),
            ],
        ),
    ]
    try:
        for name, command in commands:
            run_step(name, command, summary)
    except RuntimeError as exc:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(exc, file=sys.stderr)
        sys.exit(1)

    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    if SIM_METRICS_PATH.exists():
        try:
            summary["simulator_metrics"] = json.loads(SIM_METRICS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            summary["simulator_metrics"] = {"error": "Unable to parse simulator metrics JSON."}
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[verify_mvp] Summary written to {SUMMARY_PATH}")


if __name__ == "__main__":
    verify_mvp()
