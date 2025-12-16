# Repository Guidelines

## Project Structure & Module Organization
- `src/`: edge runtime and Safe-RAG for RK3588 nodes.
- `services/`: FastAPI and pipeline backends.
- `frontend/console-app/`: Next.js 14 console; shared UI in `frontend/shared/`.
- `scripts/`: simulators/tools such as `simulate_edge_node.py`.
- `configs/`: hardware and agent routing YAML (lower-kebab-case).
- `assets/`: diagrams, RAG corpora, telemetry.
- `tests/`: mirrors runtime; shared fixtures in `tests/data/`.
- `docs/` plus `plan1.md`/`plan2.md`: scope and stakeholder truth.
- `logs/`: gitignored sim outputs (`perf.csv`, `latest_simulation.jsonl`) to attach in PRs.

## Build, Test, and Development Commands
```bash
pip install -r requirements.txt
pnpm install
npx markdownlint "**/*.{md,txt}"
python -m pytest tests --maxfail=1
python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv
pnpm --filter frontend/console-app dev
pnpm --filter frontend/console-app lint
pnpm --filter frontend/console-app test
python scripts/verify_mvp.py
```
Run the simulator before PRs; upload `logs/perf.csv` and `logs/latest_simulation.jsonl`.

## Coding Style & Naming Conventions
- Markdown: sentence-case headings, short paragraphs.
- Python: 4-space indent, snake_case functions, PascalCase classes; configs stay lower-kebab-case.
- TypeScript/React: functional components, descriptive props; name modules by role (e.g., `router_fall`, `planner_vitals`).
- Comments stay high-level (assumptions, hardware quirks).

## Testing Guidelines
- Mirror runtime layout under `tests/` (for example, `tests/mmwave`, `tests/federated`).
- Name tests after targets (`test_mmwave_sensor.py`, `fall-detection.test.ts`).
- Aim for >=80% coverage; capture latency notes from simulator runs.
- Keep shared telemetry in `tests/data/README.md` and anonymized.

## Commit & Pull Request Guidelines
- Use Conventional Commit-lite: `<type>(scope): summary` with `type` in {docs, feat, fix, chore} and scope matching a module (`agent-flow`, `mmwave`, `console`).
- PRs cite plan sections, list verification commands, and attach screenshots or perf excerpts when UI or simulator output changes.
- State whether the console used WebSocket (`NEXT_PUBLIC_EVENTS_MODE=ws` with `NEXT_PUBLIC_EVENTS_WS`) or JSONL fallback and why.
- Link issues and note deviations from plan1/plan2 or hardware assumptions.

## Security & Configuration Tips
- Base env vars on `.env.example`; never commit secrets. Console requires `NEXT_PUBLIC_EVENTS_WS` plus `NEXT_PUBLIC_EVENTS_MODE=ws` (JSONL only as fallback).
- Keep PII out of `assets/` and `tests/data/`; scrub logs before sharing.
- When adding sensor configs, document safe defaults and bandwidth expectations in the YAML.
