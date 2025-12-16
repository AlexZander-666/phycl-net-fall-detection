#!/usr/bin/env python
"""RK3588 edge-node simulator that stitches FusionService and AgentRuntime."""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Mapping, Sequence

import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.append(str(REPO_ROOT))

from services.agent_runtime.agent_runtime import AgentRuntime
from services.edge_gateway.gateway import EdgeApiGateway
from services.fusion_runtime.fusion_service import FusionService


@dataclass(frozen=True)
class ScenarioFrame:
    name: str
    local_index: int
    total_frames: int
    frame_index: int


def parse_scenario(
    script: str,
    duration_sec: int,
    fps: int,
    fallback: str = "standing",
) -> List[ScenarioFrame]:
    total_frames = max(1, duration_sec * fps)
    frames: List[ScenarioFrame] = []
    cursor = 0

    if script:
        for token in script.split(","):
            token = token.strip()
            if not token:
                continue
            if ":" not in token:
                raise ValueError(f"Scenario token '{token}' must look like standing:3")
            name, seconds_str = token.split(":", 1)
            seconds = float(seconds_str.rstrip("sS") or 0)
            segment_frames = max(1, int(round(seconds * fps)))
            for local_idx in range(segment_frames):
                if cursor >= total_frames:
                    break
                frames.append(
                    ScenarioFrame(
                        name=name.strip(),
                        local_index=local_idx,
                        total_frames=segment_frames,
                        frame_index=cursor,
                    )
                )
                cursor += 1
            if cursor >= total_frames:
                break

    while cursor < total_frames:
        local_idx = cursor % fps
        frames.append(
            ScenarioFrame(
                name=fallback,
                local_index=local_idx,
                total_frames=fps,
                frame_index=cursor,
            )
        )
        cursor += 1

    return frames


def _per_frame_rng(seed: int, frame_index: int) -> random.Random:
    return random.Random((seed * 13) + frame_index * 101)


def generate_points(frame: ScenarioFrame, seed: int) -> List[Mapping[str, float]]:
    rng = _per_frame_rng(seed, frame.frame_index)
    point_count = 32

    if frame.name == "standing":
        z_center = 1.6 + math.sin(frame.local_index * 0.3) * 0.05
    elif frame.name == "falling":
        progress = frame.local_index / max(1, frame.total_frames - 1)
        z_center = 1.7 - (1.3 * progress)
    elif frame.name == "lying":
        z_center = 0.35 + math.sin(frame.local_index * 0.1) * 0.02
    else:
        z_center = 0.6
        point_count = 8

    points: List[Mapping[str, float]] = []
    for _ in range(point_count):
        jitter = 0.05 if frame.name != "unknown" else 0.15
        points.append(
            {
                "x": rng.uniform(-0.5, 0.5),
                "y": rng.uniform(0.5, 2.0),
                "z": max(0.05, rng.gauss(z_center, jitter)),
            }
        )
    return points


def scenario_audio_confidence(name: str) -> float:
    if name == "falling":
        return 0.85
    if name == "lying":
        return 0.4
    return 0.3 if name == "standing" else 0.2


def percentile(values: Sequence[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Simulate RK3588 edge pipeline with Fusion + Agent.")
    parser.add_argument("--config", type=Path, required=True, help="Path to rk3588 YAML config.")
    parser.add_argument(
        "--scenario",
        default="standing:3,falling:2,standing:5",
        help="Comma separated <name>:<seconds> script used to generate radar frames.",
    )
    parser.add_argument("--duration", type=int, default=10, help="Total simulation duration in seconds.")
    parser.add_argument("--frame-rate", type=int, default=10, help="Frames per second for synthetic data.")
    parser.add_argument(
        "--record",
        type=Path,
        default=Path("logs/latest_simulation.jsonl"),
        help="Path to JSONL output containing simulation events.",
    )
    parser.add_argument(
        "--metrics",
        type=Path,
        help="Optional path to dump aggregate metrics (JSON). Defaults to stdout summary only.",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for deterministic playback.")
    parser.add_argument(
        "--mode",
        choices=("synthetic", "ipc"),
        default="synthetic",
        help="Use synthetic scenario playback or subscribe to ZeroMQ IPC frames.",
    )
    parser.add_argument(
        "--endpoint",
        default="ipc:///tmp/radar_fast_loop.sock",
        help="ZeroMQ endpoint to subscribe when --mode=ipc.",
    )
    parser.add_argument(
        "--perf-csv",
        type=Path,
        default=Path("logs/perf.csv"),
        help="CSV output for latency/confidence metrics.",
    )
    parser.add_argument(
        "--gateway",
        action="store_true",
        help="Relay each fused event through EdgeApiGateway.relay_event for logging/verification.",
    )
    parser.add_argument(
        "--gateway-config",
        type=Path,
        default=None,
        help="Path to EdgeApiGateway config.yml (defaults to services/edge_gateway/config.yml).",
    )
    return parser


def write_perf_csv(perf_path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    if not rows:
        return
    perf_path.parent.mkdir(parents=True, exist_ok=True)
    file_exists = perf_path.exists()
    with perf_path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        if not file_exists:
            writer.writerow(["timestamp_utc", "frame_id", "latency_ms", "fall_state", "confidence", "scenario"])
        for row in rows:
            writer.writerow(
                [
                    row["timestamp_utc"],
                    row["frame_id"],
                    f"{row['latency_ms']:.3f}",
                    row["fall_state"],
                    f"{row['confidence']:.3f}",
                    row["scenario"],
                ]
            )


def handle_frame(
    *,
    points: Sequence[Mapping[str, float]],
    scenario: str,
    frame_identifier: str,
    audio_confidence: float,
    fusion_service: FusionService,
    agent_runtime: AgentRuntime,
    log_handle,
    fall_states: Counter,
    metrics_latency: List[float],
    metrics_confidence: List[float],
    perf_rows: List[Mapping[str, Any]],
    gateway: EdgeApiGateway | None = None,
    gateway_records: List[Mapping[str, Any]] | None = None,
) -> Mapping[str, Any]:
    start_ts = time.perf_counter()
    fusion_event = fusion_service.process(points, audio_confidence=audio_confidence)
    fusion_event = dict(fusion_event)
    confidence_value = fusion_event.get("fall_metrics", {}).get("confidence", fusion_event["late_fusion_score"])
    agent_context = dict(fusion_event)
    agent_context["confidence"] = confidence_value
    agent_event = agent_runtime.handle_event(agent_context, user_query=f"simulate::{scenario}")
    elapsed_ms = (time.perf_counter() - start_ts) * 1000
    fall_state = fusion_event.get("fall_state", "unknown")
    fall_states[fall_state] += 1
    metrics_latency.append(elapsed_ms)
    metrics_confidence.append(confidence_value)
    fusion_event["router_decision"] = agent_event.get("router_decision")
    fusion_event["planner"] = agent_event.get("planner")
    fusion_event["planner_route"] = agent_event.get("planner_route")
    fusion_event["actions"] = agent_event.get("plan", [])
    fusion_event["agent_response"] = agent_event.get("response")

    log_entry = {
        "timestamp_utc": fusion_event["timestamp_utc"],
        "event_id": fusion_event["event_id"],
        "site_id": fusion_service.site_id,
        "fall_state": fall_state,
        "confidence": confidence_value,
        "latency_ms": round(elapsed_ms, 2),
        "planner": agent_event.get("planner"),
        "planner_route": agent_event.get("planner_route"),
        "router_decision": agent_event.get("router_decision"),
        "status": agent_event.get("status"),
        "llm_mode": agent_event.get("llm_mode"),
        "fallback_actions": agent_event.get("fallback_actions") or [],
        "sensor_bundle": {
            "avg_z": fusion_event.get("fall_metrics", {}).get("avg_z"),
            "point_count": fusion_event["sensor_bundle"].get("radar_points"),
            "scenario": scenario,
        },
        "fall_metrics": fusion_event.get("fall_metrics"),
        "agent_response": agent_event.get("response"),
    }
    log_handle.write(json.dumps(log_entry, ensure_ascii=False) + "\n")
    perf_rows.append(
        {
            "timestamp_utc": fusion_event["timestamp_utc"],
            "frame_id": frame_identifier or fusion_event["event_id"],
            "latency_ms": elapsed_ms,
            "fall_state": fall_state,
            "confidence": confidence_value,
            "scenario": scenario,
        }
    )

    if gateway:
        try:
            envelope = gateway.relay_event(fusion_event)
            if gateway_records is not None:
                gateway_records.append(envelope)
        except Exception as exc:
            gateway_error = {"event_id": fusion_event["event_id"], "error": str(exc)}
            if gateway_records is not None:
                gateway_records.append(gateway_error)
            log_entry["gateway_error"] = str(exc)

    return log_entry


def run_synthetic_mode(
    *,
    args: argparse.Namespace,
    fusion_service: FusionService,
    agent_runtime: AgentRuntime,
    log_handle,
    fall_states: Counter,
    metrics_latency: List[float],
    metrics_confidence: List[float],
    perf_rows: List[Mapping[str, Any]],
    gateway: EdgeApiGateway | None = None,
    gateway_records: List[Mapping[str, Any]] | None = None,
) -> Mapping[str, Any]:
    timeline = parse_scenario(args.scenario, args.duration, args.frame_rate)
    for frame in timeline:
        points = generate_points(frame, seed=args.seed)
        audio_conf = scenario_audio_confidence(frame.name)
        handle_frame(
            points=points,
            scenario=frame.name,
            frame_identifier=f"synthetic-{frame.frame_index}",
            audio_confidence=audio_conf,
            fusion_service=fusion_service,
            agent_runtime=agent_runtime,
            log_handle=log_handle,
            fall_states=fall_states,
            metrics_latency=metrics_latency,
            metrics_confidence=metrics_confidence,
            perf_rows=perf_rows,
            gateway=gateway,
            gateway_records=gateway_records,
        )
    return {"frames": len(timeline), "scenario": args.scenario}


def run_ipc_mode(
    *,
    args: argparse.Namespace,
    fusion_service: FusionService,
    agent_runtime: AgentRuntime,
    log_handle,
    fall_states: Counter,
    metrics_latency: List[float],
    metrics_confidence: List[float],
    perf_rows: List[Mapping[str, Any]],
    gateway: EdgeApiGateway | None = None,
    gateway_records: List[Mapping[str, Any]] | None = None,
) -> Mapping[str, Any]:
    from services.fusion_runtime.ipc_bridge import RadarIPCBridge

    try:
        bridge = RadarIPCBridge(endpoint=args.endpoint)
    except RuntimeError as exc:  # pragma: no cover - requires pyzmq
        raise RuntimeError("pyzmq is required for --mode=ipc") from exc

    frames_processed = 0
    stop_at = time.time() + max(1, args.duration)
    try:
        while time.time() < stop_at:
            frame = bridge.recv_frame(timeout_ms=1000)
            if frame is None:
                continue
            frames_processed += 1
            handle_frame(
                points=frame.to_point_dicts(),
                scenario=frame.scenario(),
                frame_identifier=frame.trace_id or f"ipc-{frame.sequence}",
                audio_confidence=frame.audio_confidence(),
                fusion_service=fusion_service,
                agent_runtime=agent_runtime,
                log_handle=log_handle,
                fall_states=fall_states,
                metrics_latency=metrics_latency,
                metrics_confidence=metrics_confidence,
                perf_rows=perf_rows,
                gateway=gateway,
                gateway_records=gateway_records,
            )
    finally:
        bridge.close()
    return {"frames": frames_processed, "scenario": f"ipc@{args.endpoint}", "endpoint": args.endpoint}


def simulate_edge_node(
    args: argparse.Namespace,
    fusion_config: Path,
    agent_config: Path,
) -> None:
    fusion_service = FusionService(config_path=fusion_config)
    agent_runtime = AgentRuntime(config_path=agent_config)
    gateway: EdgeApiGateway | None = None
    if args.gateway:
        gateway_config = args.gateway_config or (REPO_ROOT / "services" / "edge_gateway" / "config.yml")
        gateway = EdgeApiGateway(config_path=gateway_config)

    record_path: Path = args.record
    record_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_latency: List[float] = []
    metrics_confidence: List[float] = []
    fall_states = Counter()
    perf_rows: List[Mapping[str, Any]] = []
    gateway_records: List[Mapping[str, Any]] = []

    with record_path.open("w", encoding="utf-8") as log_handle:
        if args.mode == "ipc":
            run_result = run_ipc_mode(
                args=args,
                fusion_service=fusion_service,
                agent_runtime=agent_runtime,
                log_handle=log_handle,
                fall_states=fall_states,
                metrics_latency=metrics_latency,
                metrics_confidence=metrics_confidence,
                perf_rows=perf_rows,
                gateway=gateway,
                gateway_records=gateway_records,
            )
        else:
            run_result = run_synthetic_mode(
                args=args,
                fusion_service=fusion_service,
                agent_runtime=agent_runtime,
                log_handle=log_handle,
                fall_states=fall_states,
                metrics_latency=metrics_latency,
                metrics_confidence=metrics_confidence,
                perf_rows=perf_rows,
                gateway=gateway,
                gateway_records=gateway_records,
            )

    summary = {
        "frames": run_result["frames"],
        "duration_sec": args.duration,
        "scenario": run_result.get("scenario", args.scenario),
        "avg_latency_ms": round(mean(metrics_latency), 2) if metrics_latency else 0.0,
        "p95_latency_ms": round(percentile(metrics_latency, 0.95), 2) if metrics_latency else 0.0,
        "fall_state_counts": dict(fall_states),
        "avg_confidence": round(mean(metrics_confidence), 2) if metrics_confidence else 0.0,
        "record_path": str(record_path),
        "site_id": fusion_service.site_id,
        "mode": args.mode,
    }
    if args.mode == "ipc":
        summary["endpoint"] = args.endpoint
    if args.gateway:
        summary["gateway_relays"] = len(gateway_records)
        if gateway_records:
            summary["gateway_last_event"] = gateway_records[-1].get("event_id")

    if args.perf_csv:
        summary["perf_csv"] = str(args.perf_csv)
        write_perf_csv(args.perf_csv, perf_rows)

    if args.metrics:
        args.metrics.parent.mkdir(parents=True, exist_ok=True)
        args.metrics.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("[Simulator] Completed edge-node run")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    repo_root = Path(__file__).resolve().parents[1]
    agent_config = repo_root / "services" / "agent_runtime" / "config.yml"
    simulate_edge_node(args, fusion_config=args.config, agent_config=agent_config)


if __name__ == "__main__":
    main()
