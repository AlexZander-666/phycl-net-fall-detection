# Stage 2 gate report

> 对应 `plan.md` 阶段二（补全核心功能）Gate；记录四大 Priority 的验收证据。

## Priority checklist

- [x] Priority 1 Fast→Slow IPC：ZeroMQ demo、模拟器 0 丢包、Watchdog 统计（`tests/mmwave/test_ipc_pipeline.py` + `logs/perf.csv` 2025-11-29）
- [x] Priority 2 跌倒检测：状态机单测、误报/漏报报表、前端联调（`tests/fusion_runtime/*` + console WebSocket/JSONL 双模式）
- [ ] Priority 3 本地 LLM：Ollama + RAG 流程、多平台回归（`AGENT_DISABLE_LLM` 默认开启，需在具备 Ollama 环境后回归）
- [ ] Priority 4 控制台实时可视化：WS schema、E2E 录屏、延迟日志（有 `/api/perf` & `/api/sim-feed`，但缺少最新 UI 录屏与截图）

## Evidence links

- Tests/logs:
  - `python -m pytest tests --maxfail=1`（记录在 `logs/summary.json`）
  - `pnpm --filter frontend/console-app lint && pnpm --filter frontend/console-app test`（由 `scripts/verify_mvp.py` 串联）
- Simulator runs:
  - `python scripts/simulate_edge_node.py --config configs/rk3588.yml --duration 60 --gateway --perf-csv logs/perf.csv --metrics logs/simulator_summary.json`
  - 最新 RAG 构建：`python scripts/build_local_rag.py ...` → `assets/rag/vector_store/manifest.json`
- PR references: 待正式 PR 将本报告链接至 `plan.md` P0/P1 条目

## Approval record

| Role | Name | Decision | Date | Notes |
| :--- | :--- | :------- | :--- | :---- |
| Backend lead | Pending | — | — | 等待确认多雷达/Timescale 方案 |
| AI 体验 | Pending | — | — | 需确认 AGENT_DISABLE_LLM 关闭后的真实链路 |
| Web 控制台 | Pending | — | — | 缺少最新录屏与事件流截图 |

## Residual risks

- Legacy tests remaining：`docs/system_todo.md` Flow 3-5 仍在开放状态，Timescale/JetStream 真机尚未接入
- Performance gaps：目前仅有 `logs/perf.csv`（60s run），尚未达到“30min 无丢包”长期 soak 测试
