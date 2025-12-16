# Summary

- Context (plan section / Flow ID):
- Changes introduced:

# Verification checklist

- [ ] `npx markdownlint "**/*.{md,txt}"`
- [ ] `python -m pytest tests --maxfail=1`
- [ ] `python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv`
- [ ] `pnpm --filter frontend/console-app lint`
- [ ] `pnpm --filter frontend/console-app test`

# Console event stream

- WebSocket endpoint (`NEXT_PUBLIC_EVENTS_WS`): <!-- required -->
- Events mode (`NEXT_PUBLIC_EVENTS_MODE`, default `ws`): <!-- required -->
- JSONL fallback note (if ws unavailable, explain mitigation and expected cut-over window):

# Perf artifacts

- Attach `logs/perf.csv` and `logs/latest_simulation.jsonl` (exported from the simulator, both files stay gitignored).
- Paste key latency/confidence metrics or screenshots in the PR description referencing the attachments.
