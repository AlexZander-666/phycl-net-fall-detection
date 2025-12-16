#!/usr/bin/env python3
"""Start-all helper placeholder.

Provides a single entry point that prints or launches the driver,
fusion, agent, and console services. During Stage 1 it defaults to a
safe dry run.
"""
from __future__ import annotations

import argparse
import subprocess
from typing import List, Sequence, Tuple

Command = Tuple[str, List[str]]

SERVICES: Sequence[Command] = (
    (
        "driver",
        ["python", "scripts/simulate_edge_node.py", "--config", "configs/rk3588.yml"],
    ),
    (
        "fusion",
        ["python", "-m", "services.fusion_runtime.fusion_service"],
    ),
    (
        "agent",
        ["python", "-m", "services.agent_runtime.agent_runtime"],
    ),
)


def run_command(name: str, command: Sequence[str], dry_run: bool) -> None:
    printable = " ".join(command)
    if dry_run:
        print(f"[start_all] {name}: {printable}")
        return
    subprocess.Popen(command)
    print(f"[start_all] launched {name} -> {printable}")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Service launcher helper")
    parser.add_argument(
        "--execute",
        action="store_true",
        help="Actually spawn the subprocesses instead of printing the plan",
    )
    args = parser.parse_args(argv)
    for service_name, command in SERVICES:
        run_command(service_name, list(command), dry_run=not args.execute)
    if not args.execute:
        print("[start_all] dry-run complete. Use --execute to spawn processes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
