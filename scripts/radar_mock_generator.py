"""Radar mock generator.

该脚本用于 Stage-1 仿真链路：在 PC 上复现 TLV 流，供 C++ 快回路消费。
支持 CLI 配置帧率/场景脚本/噪声参数，确保与《V2 纯软件仿真开发指南》要求一致。
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import math
import os
import random
import struct
from typing import Dict, List, Sequence, Tuple

HEADER_MAGIC = b"\x55\xAA\x01\x00"


@dataclasses.dataclass
class ScenarioSegment:
    name: str
    frames: int


@dataclasses.dataclass
class FrameContext:
    name: str
    local_frame: int
    total_frames: int


def generate_noisy_point(
    base_x: float,
    base_y: float,
    base_z: float,
    jitter: float,
    velocity_bias: float = 0.0,
) -> Tuple[float, float, float, float, int]:
    """Return a noisy radar point (x, y, z, v, snr)."""

    x = base_x + random.gauss(0, jitter)
    y = base_y + random.gauss(0, jitter)
    z = base_z + random.gauss(0, jitter)
    v = velocity_bias + random.gauss(0, 0.1)
    snr = random.randint(100, 255)
    return x, y, z, v, snr


def parse_scenario_script(
    script: str,
    fps: int,
    duration_sec: int,
    fallback: str = "standing",
) -> List[FrameContext]:
    total_frames = duration_sec * fps
    segments: List[ScenarioSegment] = []

    if script:
        for token in script.split(","):
            token = token.strip()
            if not token:
                continue
            if ":" not in token:
                raise ValueError(f"Scenario token '{token}' must look like standing:3")
            name, seconds_str = token.split(":", 1)
            seconds = float(seconds_str.rstrip("sS"))
            frames = max(1, int(round(seconds * fps)))
            segments.append(ScenarioSegment(name=name.strip(), frames=frames))

    if not segments:
        segments.append(ScenarioSegment(name=fallback, frames=total_frames))

    timeline: List[FrameContext] = []
    for seg in segments:
        for local_idx in range(seg.frames):
            if len(timeline) >= total_frames:
                break
            timeline.append(FrameContext(seg.name, local_idx, seg.frames))
        if len(timeline) >= total_frames:
            break

    while len(timeline) < total_frames:
        local_idx = len(timeline) % fps
        timeline.append(FrameContext(fallback, local_idx, fps))

    return timeline


def create_frame(
    ctx: FrameContext,
    jitter: float,
    reflections_range: Tuple[int, int],
    clutter_range: Tuple[int, int],
) -> bytearray:
    """Generate TLV payload for a single frame."""

    points: List[Tuple[float, float, float, float, int]] = []
    reflections = random.randint(*reflections_range)

    if ctx.name == "standing":
        z_center = 1.7 + math.sin(ctx.local_frame * 0.1) * 0.02
        for _ in range(reflections):
            points.append(generate_noisy_point(1.0, 2.0, z_center, jitter))
    elif ctx.name == "falling":
        progress = min(1.0, ctx.local_frame / max(1, ctx.total_frames - 1))
        z_center = 1.7 - (1.5 * progress)
        for _ in range(reflections):
            point = list(
                generate_noisy_point(1.0, 2.0, z_center, jitter, velocity_bias=-2.5)
            )
            point[3] += random.gauss(0, 0.3)
            points.append(tuple(point))
    elif ctx.name == "lying":
        z_center = 0.35 + math.sin(ctx.local_frame * 0.05) * 0.01
        for _ in range(max(2, reflections // 2)):
            points.append(generate_noisy_point(0.8, 1.5, z_center, jitter * 1.5))
    elif ctx.name == "sitting":
        z_center = 0.95 + math.sin(ctx.local_frame * 0.08) * 0.02
        for _ in range(max(3, reflections // 2)):
            points.append(generate_noisy_point(1.2, 1.8, z_center, jitter))
    else:
        # Unknown/idle scenarios emit only clutter
        points.clear()

    clutter_points = random.randint(*clutter_range)
    for _ in range(clutter_points):
        points.append(
            (
                random.uniform(-2.0, 2.0),
                random.uniform(0.0, 4.0),
                random.uniform(0.0, 0.5),
                0.0,
                50,
            )
        )

    payload = bytearray()
    for x, y, z, v, snr in points:
        payload.extend(struct.pack("ffffh", x, y, z, v, int(snr)))
    return payload


def generate_mock_stream(
    filename: str,
    duration_sec: int,
    fps: int,
    scenario_script: str,
    jitter: float,
    reflections_range: Tuple[int, int],
    clutter_range: Tuple[int, int],
    metadata_path: str | None = None,
    seed: int | None = None,
) -> None:
    if fps <= 0 or duration_sec <= 0:
        raise ValueError("fps and duration_sec must be positive")

    if seed is not None:
        random.seed(seed)

    timeline = parse_scenario_script(scenario_script, fps, duration_sec)
    total_frames = len(timeline)
    stats: Dict[str, int] = {}

    with open(filename, "wb") as handle:
        for frame_idx, ctx in enumerate(timeline):
            payload = create_frame(ctx, jitter, reflections_range, clutter_range)
            total_len = 12 + len(payload)

            handle.write(HEADER_MAGIC)
            handle.write(struct.pack("I", total_len))
            handle.write(struct.pack("I", frame_idx))
            handle.write(payload)

            stats[ctx.name] = stats.get(ctx.name, 0) + 1

    file_size = os.path.getsize(filename)
    print(
        f"Generated {total_frames} frames ({duration_sec}s @ {fps}fps) -> {file_size / 1024:.2f} KB"
    )
    print("Scenario distribution:")
    for name, count in stats.items():
        print(f"  - {name}: {count} frames")

    if metadata_path:
        metadata = {
            "duration_sec": duration_sec,
            "fps": fps,
            "frames": total_frames,
            "scenario_script": scenario_script,
            "stats": stats,
            "payload_bytes": file_size,
        }
        with open(metadata_path, "w", encoding="utf-8") as meta:
            json.dump(metadata, meta, ensure_ascii=False, indent=2)
        print(f"Metadata saved to {metadata_path}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate mock TLV radar stream")
    parser.add_argument("--output", default="mock_radar_stream.bin", help="Output file path")
    parser.add_argument("--duration", type=int, default=10, help="Duration in seconds")
    parser.add_argument("--fps", type=int, default=10, help="Frames per second")
    parser.add_argument(
        "--scenario",
        default="standing:3,falling:1,standing:6",
        help="Comma separated <name>:<seconds> script",
    )
    parser.add_argument("--jitter", type=float, default=0.05, help="Std dev for xyz jitter (meters)")
    parser.add_argument(
        "--reflections",
        type=int,
        nargs=2,
        metavar=("MIN", "MAX"),
        default=(5, 10),
        help="Range of reflection points per frame",
    )
    parser.add_argument(
        "--clutter",
        type=int,
        nargs=2,
        metavar=("MIN", "MAX"),
        default=(2, 5),
        help="Range of clutter points per frame",
    )
    parser.add_argument("--metadata", help="Optional metadata output path")
    parser.add_argument("--seed", type=int, help="Optional RNG seed for reproducibility")
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    reflections = tuple(sorted(args.reflections))
    clutter = tuple(sorted(args.clutter))

    generate_mock_stream(
        filename=args.output,
        duration_sec=args.duration,
        fps=args.fps,
        scenario_script=args.scenario,
        jitter=args.jitter,
        reflections_range=(int(reflections[0]), int(reflections[1])),
        clutter_range=(int(clutter[0]), int(clutter[1])),
        metadata_path=args.metadata,
        seed=args.seed,
    )


if __name__ == "__main__":  # pragma: no cover - CLI entry
    main()
