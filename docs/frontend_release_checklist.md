# Frontend release checklist

This document tracks the observability, QA, and release-gating steps referenced in
`docs/frontend_todo.md` item 8. Update it whenever the workflow or tooling changes.

## Mandatory commands per PR

1. `npx markdownlint "**/*.{md,txt}"` (expected to warn on historical files listed in AGENTS.md).
2. `python -m pytest tests --maxfail=1`.
3. `pnpm -r --filter ./frontend/console-app test && pnpm -r --filter ./frontend/elder-client test`.
4. `flutter test frontend/technician-app`.

## Nightly simulator loop

- Job: `.github/workflows/nightly-sim.yml` (see repo) runs `python scripts/simulate_edge_node.py --config configs/rk3588.yml`.
- Artifacts: upload logs to `assets/observability/nightly/` with a README summarizing the key latency metrics.

## Telemetry/logging

- React/Tauri clients use `@v2/logging` (see `frontend/shared/logging/src/logger.ts`) to stream UI events to the backend.
- Flutter client uses `TelemetryLogger` in `lib/logging/logger.dart` which should eventually forward logs via MQTT/NATS.

## Release package attachments

- Latest simulator log snippet (`logs/simulator/*.txt`).
- Screenshot of Grafana edge dashboard stored under `assets/observability/grafana/`.
- Summary of QA commands + git commit for `api-specs`.
