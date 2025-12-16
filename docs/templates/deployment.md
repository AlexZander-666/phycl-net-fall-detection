# Deployment template (MVP)

> Use this模板 to记录 Stage1-3 的部署/回滚流程；参照 `plan.md` §5 回滚步骤。

## Environment prerequisites

- RK3588 开发板或 x86 开发机，Python 3.11 + Node 20 + pnpm 10
- ZeroMQ runtime、Ollama 0.1.x、ChromaDB 0.4.22、本地模型缓存
- `configs/rk3588.yml` 更新为现场 site_id/telemetry topic

## Install checklist

1. `pnpm install && pnpm lint`
2. `python -m pytest tests --maxfail=1`
3. `python scripts/simulate_edge_node.py --config configs/rk3588.yml`
4. Capture latency logs → `docs/reports/perf_YYYYMMDD.md`

## Rollback checklist

1. Stop services：`python scripts/stop_all.py`
2. `git checkout <tag>` + reinstall deps
3. Restart：`python scripts/start_all.py --mode prod`
4. Verify：`python scripts/healthcheck.py`
5. Update `errors.md` 状态为 Resolved/Investigating
