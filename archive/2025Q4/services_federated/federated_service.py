from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List, Mapping, MutableMapping


def load_simple_config(path: Path) -> Mapping[str, str]:
    config: MutableMapping[str, str] = {}
    if not path.exists():
        raise FileNotFoundError(f"Federated config not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        for raw_line in handle:
            line = raw_line.split("#", 1)[0].strip()
            if not line or ":" not in line:
                continue
            key, value = line.split(":", 1)
            config[key.strip()] = value.strip()
    return config


class FederatedCoordinator:
    """Stub Flower/OpenFL coordinator for Flow 4 scaffolding."""

    def __init__(self, config_path: Path) -> None:
        self.config = load_simple_config(config_path)
        self.tasks: List[Dict[str, Any]] = []
        self.updates: List[Dict[str, Any]] = []
        self.aggregates: List[Dict[str, Any]] = []
        self.ota_packages: List[Dict[str, Any]] = []

    def publish_task(self, model_version: str, window: int) -> Mapping[str, Any]:
        task = {
            "task_id": f"task-{len(self.tasks) + 1}",
            "model_version": model_version,
            "window": window,
            "topic": self.config.get("flower_topic"),
            "published_at": time.time(),
        }
        self.tasks.append(task)
        return task

    def record_update(self, task_id: str, client_id: str, metrics: Mapping[str, Any]) -> Mapping[str, Any]:
        update = {
            "task_id": task_id,
            "client_id": client_id,
            "metrics": dict(metrics),
            "dp_noise": float(self.config.get("dp_noise", "1.0")),
        }
        self.updates.append(update)
        return update

    def aggregate_updates(self, task_id: str) -> Mapping[str, Any]:
        relevant = [u for u in self.updates if u["task_id"] == task_id]
        aggregate = {
            "task_id": task_id,
            "client_updates": len(relevant),
            "analytics_table": self.config.get("analytics_table"),
            "ota_bucket": self.config.get("ota_bucket"),
            "ota_version": f"{task_id}-v{len(self.aggregates) + 1}",
        }
        self.aggregates.append(aggregate)
        return aggregate

    def prepare_ota_package(self, model_version: str) -> Mapping[str, Any]:
        manifest = {
            "ota_version": model_version,
            "artifact_url": f"s3://{self.config.get('ota_bucket')}/{model_version}.tar.gz",
            "signature": f"sig-{model_version}",
            "policy_tags": ["federated-model"],
        }
        self.ota_packages.append(manifest)
        return manifest
