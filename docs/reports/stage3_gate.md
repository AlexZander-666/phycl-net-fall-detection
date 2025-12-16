# Stage 3 gate report

> 对应 `plan.md` “验收与运营移交”阶段，聚焦 CI/模拟器/文档三大出口，确保 PR 交付可直接发布。

## Acceptance checklist

- [x] CI parity：`.github/workflows/frontend-ci.yml`、`nightly-sim.yml` 与 `scripts/verify_mvp.py` 三方命令一致，覆盖 markdownlint / pytest / simulator / console lint-test
- [x] Safe-RAG 资产：`assets/rag/corpus` + `assets/rag/vector_store/manifest.json` 已构建并记录源数据字段 (`tests/data/README.md`)
- [ ] Console 录屏 & Perf 附件：最新 UI 截图、`logs/perf.csv`、`logs/latest_simulation.jsonl` 已上传至 GitHub PR
- [ ] Stakeholder briefing：向产品/运营输出 Stage 3 报告与残留风险

## Evidence links

- CI 同步：`requirements.txt`、`.env.example`、`scripts/verify_mvp.py`（2025-11-29 更新）
- Simulator / Perf：`logs/perf.csv`、`logs/latest_simulation.jsonl`、`logs/simulator_summary.json`、`logs/summary.json`
- Safe-RAG：`assets/rag/corpus/*.md`、`assets/rag/vector_store/manifest.json`
- Console：`frontend/console-app/src/lib/eventStream.test.ts`（Vitest 起始覆盖）；UI 录屏仍待补齐

## Approval record

| Role | Name | Decision | Date | Notes |
| --- | --- | --- | --- | --- |
| Release manager | Pending | — | — | 待提交含截图/Perf 附件的正式 PR |
| Operations | Pending | — | — | 需要完成 Stage 3 briefing |

## Open items

- 更新 PR 描述模板中的“附件”部分并在首次 Stage 3 PR 中附上证据
- 当 AGENT_DISABLE_LLM=0 环境可用时补跑真实 LLM + Console 录屏
