# Repository Guidelines

## Project structure & module organization

Treat `plan1.md`, `plan2.md`, `agent.txt`, and `项目介绍.txt` as the canonical
story for scope and stakeholders. Update these files instead of duplicating
content elsewhere. Long-form specs, BOM tables, and firmware notes should move
into `docs/` once they outgrow the repo root, while executable simulators belong
under `src/<module>` for edge nodes or `services/<name>` for cloud workloads.
Place diagrams and telemetry curves in `assets/` (for example,
`assets/mmwave/fall-detection.png`) so cross references stay stable.

## Build, test, and development commands

Run the following before every PR to keep documentation, services, and the
console in sync:

```bash
npx markdownlint "**/*.{md,txt}"
python -m pytest tests --maxfail=1
python scripts/simulate_edge_node.py --config configs/rk3588.yml --gateway --perf-csv logs/perf.csv
pnpm --filter frontend/console-app lint
pnpm --filter frontend/console-app test
```

These commands gate markdown quality, unit coverage, and the simulator perf
baseline. The simulator writes `logs/perf.csv` and `logs/latest_simulation.jsonl`
which stay gitignored but must be uploaded with every PR (see below).

## Console event-stream policy

Set both `NEXT_PUBLIC_EVENTS_WS` and `NEXT_PUBLIC_EVENTS_MODE=ws` in `.env`,
`.env.local`, CI runners, and deployment manifests. The console must default to
WebSocket streaming whenever `NEXT_PUBLIC_EVENTS_WS` is present. The JSONL feed
(`NEXT_PUBLIC_EVENTS_MODE=jsonl`) is a fallback for hardware outages only; any
PR using the fallback needs to note the reason plus the planned cut-over time in
the summary and PR template. Drag the latest `logs/perf.csv` and
`logs/latest_simulation.jsonl` into the GitHub PR description so reviewers can
inspect latency/confidence metrics alongside console screenshots.

## Coding style & naming conventions

Use sentence case headings in Markdown and keep paragraphs under roughly
120 words for readability. Python modules use four-space indentation, snake_case
functions, and PascalCase classes. Hardware configs must use lower-kebab-case
filenames (for example, `mmwave-sensor.cfg`). When mirroring agent workflows,
prefix routers, planners, or tools with their role (such as `router_fall`,
`planner_vitals`) so they line up with the terminology from `agent.txt`.
Comments should stay high-level and call out modeling assumptions or hardware
quirks rather than restating variable names.

## Testing guidelines

Mirror the runtime structure inside `tests/` (for example, `tests/mmwave`,
`tests/federated`) and align filenames with the modules they cover. Keep
fixtures anonymous and place shared telemetry under `tests/data/README.md`.
Target at least 80% coverage for executable code. Capture timing metrics via
the simulator and paste before/after numbers inside each PR alongside the perf
artifacts that were uploaded.

## Commit & Pull Request guidelines

Follow the lightweight Conventional Commits variant `<type>(scope): summary`
where `type ∈ {docs, feat, fix, chore}` and `scope` mirrors a module (for
example, `agent-flow`, `mmwave`, `doc`). Every PR must (1) cite the relevant
plan section, (2) check off the verification commands listed earlier, (3) embed
screenshots or perf excerpts when UI or simulator output changes, and (4)
explicitly mention whether the console is using WebSocket or JSONL fallback.
Link to stakeholder notes whenever hardware decisions deviate from Plan 1/2 to
maintain traceability.

## Unfinished-work reporting

When a task cannot be completed before handoff, document the remaining steps,
observed failure modes, and exact error messages or logs. Update the shared
todo/checklist entry with those diagnostics so the next assignee can resume
quickly. Additionally, log every unfinished task and its blocking reasons in
`errors.md` so the failure record stays centralized.

## Error logging location

Capture every error message or stack trace in `errors.md` and reference its
section whenever summarizing failures. The file doubles as the single source of
truth for unresolved simulator, CI, or lint problems.
