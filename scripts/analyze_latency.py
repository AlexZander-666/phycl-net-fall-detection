#!/usr/bin/env python3
"""Latency log analyzer placeholder.

Consumes a JSONL log (as produced by scripts/simulate_edge_node.py when
`--record` is supported later) and emits simple summary statistics.
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import statistics
from typing import Dict, Iterable, List, Sequence

Event = Dict[str, object]


def load_events(log_path: pathlib.Path) -> List[Event]:
    events: List[Event] = []
    with log_path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            events.append(json.loads(raw_line))
    if not events:
        raise ValueError(f"Event log {log_path} is empty")
    return events


def extract_metric(event: Event, metric_name: str):
    if metric_name == "latency":
        return event.get("latency_ms") or event.get("ingest_latency_ms")
    if metric_name == "ws_drop":
        flag = event.get("ws_drop") or event.get("ws_dropped")
        return 1 if flag else 0
    return event.get(metric_name)


def summarize_metric(events: Iterable[Event], metric_name: str) -> Dict[str, float]:
    values: List[float] = []
    for event in events:
        value = extract_metric(event, metric_name)
        if value is None:
            continue
        try:
            values.append(float(value))
        except (TypeError, ValueError):
            continue
    if not values:
        return {"metric": metric_name, "count": 0, "avg": 0.0, "p50": 0.0, "p95": 0.0}
    avg = sum(values) / len(values)
    p50 = statistics.median(values)
    p95 = (
        statistics.quantiles(values, n=20)[-1]
        if len(values) >= 2
        else values[0]
    )
    return {
        "metric": metric_name,
        "count": len(values),
        "avg": round(avg, 3),
        "p50": round(p50, 3),
        "p95": round(p95, 3),
    }


def write_csv(rows: Sequence[Dict[str, float]], target_path: pathlib.Path) -> None:
    if not rows:
        return
    with target_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Latency analyzer helper")
    parser.add_argument("log", type=pathlib.Path, help="Path to JSONL events log")
    parser.add_argument(
        "--metrics",
        default="latency",
        help="Comma separated list of metric keys (e.g. latency,ws_drop)",
    )
    parser.add_argument(
        "--output",
        type=pathlib.Path,
        default=None,
        help="Optional CSV file to store the summary",
    )
    args = parser.parse_args(argv)
    if not args.log.exists():
        raise FileNotFoundError(f"Log file {args.log} not found")
    events = load_events(args.log)
    metric_names = [name.strip() for name in args.metrics.split(",") if name.strip()]
    rows = [summarize_metric(events, name) for name in metric_names]
    for row in rows:
        print(f"[analyze_latency] {row['metric']}: avg={row['avg']} p95={row['p95']} count={row['count']}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        write_csv(rows, args.output)
        print(f"[analyze_latency] wrote CSV -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
