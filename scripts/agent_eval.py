#!/usr/bin/env python3
"""Minimal agent evaluation harness placeholder.

This script lets Stage 1 collect baseline metrics even before the
LLM/RAG wiring is finished. It loads a small JSONL dataset and runs a
mock scoring loop so downstream automation can treat the output as a
real evaluation report.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import statistics
import sys
import time
from typing import Iterable, List, Sequence

DatasetItem = dict


def load_dataset(dataset_path: pathlib.Path) -> List[DatasetItem]:
    """Load JSONL dataset and keep minimal validation in place."""
    rows: List[DatasetItem] = []
    with dataset_path.open("r", encoding="utf-8") as handle:
        for line_no, raw_line in enumerate(handle, 1):
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            try:
                parsed = json.loads(raw_line)
            except json.JSONDecodeError as exc:  # pragma: no cover - log path only
                raise ValueError(
                    f"Invalid JSON on line {line_no} of {dataset_path}: {exc}"
                ) from exc
            rows.append(parsed)
    if not rows:
        raise ValueError(f"Dataset {dataset_path} is empty")
    return rows


def mock_agent_response(question: str) -> str:
    """Return a deterministic placeholder answer."""
    normalized = question.strip().lower()
    if "药" in normalized or "medicine" in normalized:
        return "本地占位：请遵医嘱使用处方药。"
    if "政策" in normalized or "policy" in normalized:
        return "本地占位：根据上海民政局 2025 指南，居家护理可申请补贴。"
    return "本地占位：请联系护理人员获取更多帮助。"


def score_answer(expected_keywords: Sequence[str], actual_answer: str) -> bool:
    """Simple keyword based scoring function."""
    if not expected_keywords:
        return True
    matched = [kw for kw in expected_keywords if kw.lower() in actual_answer.lower()]
    return len(matched) == len(expected_keywords)


def evaluate(dataset: Iterable[DatasetItem]) -> dict:
    """Evaluate dataset using the mock agent response."""
    total = 0
    correct = 0
    latencies_ms: List[float] = []
    for item in dataset:
        total += 1
        started = time.perf_counter()
        answer = mock_agent_response(item.get("question", ""))
        elapsed_ms = (time.perf_counter() - started) * 1000
        latencies_ms.append(elapsed_ms)
        if score_answer(item.get("expected_keywords", []), answer):
            correct += 1
    accuracy = correct / total if total else 0.0
    p95_latency = (
        statistics.quantiles(latencies_ms, n=20)[-1]
        if len(latencies_ms) >= 2
        else latencies_ms[0] if latencies_ms else 0.0
    )
    return {
        "total": total,
        "correct": correct,
        "accuracy": round(accuracy, 3),
        "avg_latency_ms": round(sum(latencies_ms) / len(latencies_ms), 3)
        if latencies_ms
        else 0.0,
        "p95_latency_ms": round(p95_latency, 3),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mock agent evaluation helper")
    parser.add_argument(
        "--dataset",
        type=pathlib.Path,
        default=pathlib.Path("tests/data/qa/policy_qa.jsonl"),
        help="Path to JSONL dataset with question/expected_keywords fields",
    )
    parser.add_argument(
        "--max-questions",
        type=int,
        default=None,
        help="Optionally clamp the number of samples processed",
    )
    args = parser.parse_args(argv)
    if not args.dataset.exists():
        raise FileNotFoundError(
            f"Dataset {args.dataset} does not exist. Please create it first."
        )
    dataset = load_dataset(args.dataset)
    if args.max_questions is not None:
        dataset = dataset[: args.max_questions]
    metrics = evaluate(dataset)
    print("[AgentEval] dataset=", args.dataset)
    for key, value in metrics.items():
        print(f"[AgentEval] {key}: {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
