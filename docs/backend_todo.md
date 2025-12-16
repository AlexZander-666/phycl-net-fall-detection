# Backend remediation todo list

This checklist organizes the backend recovery tracks so the edge/cloud stack can meet the front-end
contracts described in plan1.md, plan2.md, agent.txt, and frontend_dev_flow.md.
Each flow lists only the sequence of activities; implementation details will be filled later.

> 2025-11-27 Scope freeze：联邦学习、OTA、技术员端相关条目按 [MVP_SCOPE.md](../MVP_SCOPE.md) 归档，后续待办仅保留 MVP 必需能力。

## Flow todo list

- [x] Flow 1 - Event schema and JetStream alignment
  1. Co-review the front-end event fields (event_id, severity, sensor_bundle, router_decision)
     with the fusion and agent squads and freeze the JSON layout in docs/backend_dev_flow.md。
     **完成**：新增 §7.2 并附 JSON 示例及严重度算法。
  2. Update api-specs/openapi.yml and api-specs/proto/* with the agreed schema, JetStream
     subject names, and Timescale retention guidance before any code touch。
     **完成**：新建 `api-specs/openapi.yml` 与 `api-specs/proto/events.proto`。
  3. Extend services/fusion_runtime and services/edge_gateway to generate event_id timestamps,
     severity normalization, and Timescale inserts, then wire the JetStream publisher。
     **完成**：Fusion 生成 UUID、severity、JetStream/Timescale mock；Gateway relay_event 校验 event。
  4. Validate with python -m pytest tests/fusion_runtime and python scripts/simulate_edge_node.py
     --config configs/rk3588.yml, and capture payload samples for the front-end WebSocket mocks。
     **完成**：`python -m pytest tests/fusion_runtime tests/edge_gateway` +
     `python scripts/simulate_edge_node.py --config configs/rk3588.yml`；输出日志现已包含 EventEnvelope。

- [x] Flow 2 - /agent/v1 contract and planner runtime
  1. Map the `/agent/v1/session` and `/agent/v1/chat` payloads to every front-end surface
     (console timeline, elder UI, technician tablet) and record the headers or auth scheme in
     docs/backend_dev_flow.md。**完成**：新增 §6.1，描述 header、payload 以及 UI 依赖。
  2. Draft the REST plus gRPC signatures in api-specs, including planner name, plan steps,
     citations, and Safe-RAG flags, and circulate them with the front-end leads。
     **完成**：`api-specs/openapi.yml` 扩充 Session/Chat schema；新增 `api-specs/proto/agent.proto`。
  3. Wrap services/agent_runtime inside a FastAPI or gRPC shell that calls Router, Planner,
     Safe-RAG guard, and downstream actuators; keep LangGraph plan diagrams in
     docs/backend_dev_flow.md。**完成**：`services/agent_runtime/api_server.py` 提供共享服务层及 FastAPI 装配。
  4. Add contract tests under tests/agent_runtime plus smoke flows in
     python scripts/simulate_edge_node.py and share example responses for front-end mocking。
     **完成**：`python -m pytest tests/agent_runtime tests/fusion_runtime tests/edge_gateway`；
     新增 `tests/agent_runtime/test_api_server.py`。

- [x] Flow 3 - Edge gateway onboarding and diagnostics
  1. Trace the `/edge/onboarding`, `/agent/v1/session`, and `/diagnostics/*` flows between onsite
     technicians and the cloud console, documenting the mTLS and SPIFFE identities in
     docs/backend_dev_flow.md。**完成**：新增 §5.5 描述 mTLS/SPIFFE 与事件桥接。
  2. Design the provisioning steps (certificate enrollment, shared memory snapshot negotiation,
     failover) together with the firmware engineers and record the checklists in
     docs/目录指南.md。**完成**：目录指南新增 “Edge Gateway Onboarding Checklist”。
  3. Implement the authenticated endpoints plus MQTT and NATS bridging inside
     services/edge_gateway, ensuring the diagnostics payload matches the front-end technician panel。
     **完成**：Gateway 现含证书签发、MQTT/NATS mock 桥接、diagnostics 回填 last_event。
  4. Re-run pytest tests/edge_gateway and python scripts/simulate_edge_node.py to confirm
     onboarding telemetry renders correctly in the technician mock UI。
     **完成**：`python -m pytest tests/edge_gateway` +
     `python scripts/simulate_edge_node.py --config configs/rk3588.yml`。

- [x] Flow 4 - Cloud API and api-specs scaffolding
  1. Create services/cloud_api skeletons that match the directory expectations listed in
     docs/backend_dev_flow.md and docs/目录指南.md；联邦学习目录已移至 `archive/2025Q4/`，
     仅保留文档引用。**完成**：新增 `services/cloud_api/api.py` 并记录归档结论。
  2. Populate api-specs/openapi.yml and api-specs/proto/* with Auth, Device Registry, Policy,
     RAG ingest, Event Relay, Analytics, and Audit definitions, including WebSocket channel metadata。
     **完成**：OpenAPI 增补 `x-data-source`、EventEnvelope/Session/Chat schema；proto 现仅保留
     `agent.proto`、`events.proto`、`policy.proto`。
  3. Map each endpoint to its数据源 (Postgres, Timescale, Chroma, MinIO, JetStream) and queue routing,
     then link the responsibilities back to the front-end workflow diagrams。
     **完成**：`docs/backend_dev_flow.md` §6.2 描述数据源映射；`CloudApiService.describe_endpoint` 暴露血缘。
  4. Establish pytest suites (tests/cloud_api) and baseline simulator runs so contract drift is caught
     before the front-end consumes the APIs。联邦学习用例停止维护，仅保留历史日志。
     **完成**：`python -m pytest tests/cloud_api`。

- [x] Flow 5 - Knowledge ingest and Safe-RAG pipeline
  1. Align the `/api/v1/rag/upload` UX from frontend_dev_flow.md with the backend ingestion steps
     (MinIO staging, Safe-RAG audit, vector sync) and describe the choreography in
     docs/backend_dev_flow.md。**完成**：新增 §7.3 说明 RAG 上传/回滚流程。
  2. Specify the metadata schema (source, origin, effective dates, policy tags) in api-specs and
     tests/data README, ensuring it supports bilingual content and audit trails。
     **完成**：更新 `api-specs/openapi.yml` `RagUpload` schema、补充 `tests/data/README.md`。
  3. Build the ingestion service plan (Celery, Temporal, or NATS JetStream consumers) plus the
     MedicalIntentGuard hooks, and note the rollback or retry procedure in docs/目录变更清单.md。
     **完成**：新增 `services/cloud_api/rag_ingest.py`、`tests/cloud_api/test_rag_ingest.py`，
     并在 `docs/目录变更清单.md` 记录 rollback checklist。
  4. Exercise pytest tests/safe_rag and a simulated upload through scripts/simulate_edge_node.py
     to confirm the end-to-end flow before exposing the UI。
     **完成**：`python -m pytest tests/safe_rag tests/cloud_api/test_rag_ingest.py` +
     `python scripts/simulate_edge_node.py --config configs/rk3588.yml`（输出 Mock RAG upload）。
