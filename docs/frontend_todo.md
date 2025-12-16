# Frontend remediation todo (flow draft)

## Goal

Provide a single flow-first backlog for bringing the console and elder-facing clients online so
they can interoperate with the existing edge and cloud services without introducing
implementation-level code yet（technician tablet flows已冻结，见下方说明）。

> 2025-11-20 决议：`frontend/technician-app/` 已冻结，以下条目仅保留历史上下文；后续若需恢复请在 `docs/目录变更清单.md` 登记新线程。

## Flow todo list

1. [x] Bootstrap the multi-surface workspace — create the `/frontend` tree described in
   `docs/frontend_dev_flow.md`（console-app、elder-client、shared assets；technician-app 记录保留在文档中），
   并配置 pnpm、Flutter 与 Tauri 工具链、lint/test 命令、CI hooks 及 `.env.example`。
2. [x] Publish shared API contracts — add `api-specs/openapi.yml` and `api-specs/proto/*.proto`，
   mirror the endpoints listed in `docs/backend_dev_flow.md` §6，wire OpenAPI Generator/protoc steps
   for every app, and document version headers plus compatibility gates。
3. [x] Implement identity and session handshake — integrate Keycloak/OIDC login, role-based guards,
   token refresh, and the `/agent/v1/session` exchange defined by `services/edge_gateway/gateway.py`，
   then expose a shared session kit the active clients can reuse。
4. [x] Stand up real-time event ingestion — ship WebSocket or MQTT-over-WebSocket bridges for the
   console and local gRPC sockets for the elder client so each surface can consume the `edge.events`
   stream emitted by `services/fusion_runtime/fusion_service.py` and persist trace identifiers for audit。
5. [x] Deliver operations console flows — cover device registry, policy drafting, event triage，
   RAG upload, and analytics screens against `/api/v1/devices`, `/api/v1/policies`，
   `/api/v1/events`, and `/api/v1/analytics`, plus JSON Schema validation and Safe-RAG previews
   before submit。
6. [x] Deliver elder client interaction flows — connect wake-word and voice UI to the local Agent
   Runtime outputs (`router_decision`, `planner`, `rag_ok`), render confirmation dialogs with
   disclaimers, and stream caregiver calls or light/audio cues through the gateway APIs。
7. [x] Wire observability, QA, and release gating — add shared logging and telemetry upload，
   run `npx markdownlint`, `python -m pytest`, and the relevant front-end test suites in CI，
   exercise `python scripts/simulate_edge_node.py --config configs/rk3588.yml` during nightly builds，
   and capture simulator or Grafana screenshots for each release package。

## MVP console verification checklist

- [ ] Run `python scripts/simulate_edge_node.py --config configs/rk3588.yml --scenario "standing:3,falling:2"`
  before UI testing so `logs/latest_simulation.jsonl` contains fresh `fall_state`, `latency_ms`, and
  `planner_route` fields。
- [ ] In dev mode, start `frontend/console-app` and confirm `/api/sim-feed` reads the JSONL log while
  the UI renders fall-status badges（standing=绿、falling=黄、lying=红）与 `latency_ms` 数字；
  在 prod 模式将 `NEXT_PUBLIC_EVENTS_MODE=ws` 切换回 WebSocket。
- [ ] Capture a screenshot of the console list showing至少一个 `router_fall_emergency` 路由样例，
  并将图片附在 PR 描述或 `assets/console/` 中便于评审复现。
