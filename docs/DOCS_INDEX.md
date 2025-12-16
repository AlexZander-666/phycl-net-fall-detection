# Documentation Index

This repository has multiple doc clusters. Use the paths below to find the right references quickly.

## Governance & Contribution
- `AGENTS.md` (root): global repo rules, build/test commands, naming.
- `docs/CONTRIBUTING.md`: contribution and review process.
- `archive/` (e.g., `archive/2025Q4`): parked or historical materials; latest cleanup snapshots live in `archive/docs_cleanup_2025-12-13/`.

## Project Overviews
- `README.md`: top-level project overview.
- `api-specs/README.md` and `api-specs/proto/STATUS.md`: API specs status.
- `frontend/README.md`, `frontend/console-app/README.md`, `frontend/shared/README.md`: console and shared UI overview.

## Training & Experiments (大创)
- `大创/AGENTS.md`: training-side rules and commands.
- `大创/ABLATION_QUEUE_CONFIG.md`, `大创/AUTO_MONITOR_README.md`: ablation queues and monitoring.
- Plans/status: `大创/TASK_STATUS.md`, `大创/TRAINING_STATUS_OPTIMIZED.md`, `大创/STAGE_2_TRAINING_PLAN.md`.
- Reports/summaries: `大创/FINAL_TRAINING_CONFIG_REPORT.md`, `大创/MODEL_TRAINING_SUMMARY.md`, `大创/GPU_OPTIMIZATION_CONFIG.md`, `大创/outputs/DIAGNOSIS_FINAL.md`.
- Research notes: `大创/SCI_论文改进综合方案_完整审查版.md`, `大创/SCI_待完成任务_4090优化方案.md`, `大创/CLAUDE.md`.

## Deployment & Operations
- `docs/deployment/edge-provision.md`, `docs/deployment/ollama-setup.md`, `docs/templates/deployment.md`: deployment guides and templates.
- `assets/observability/README.md`: observability assets.

## Backend & Frontend Development
- Backend: `docs/backend_dev_flow.md`, `docs/backend_todo.md`.
- Frontend: `docs/frontend_dev_flow.md`, `docs/frontend_todo.md`, `docs/frontend_release_checklist.md`, `frontend/console-app/docs/ui-notes.md`.
- Shared proto/session notes: `frontend/shared/proto/README.md`, `frontend/shared/session/README.md`.

## Reports & Checkpoints
- `docs/reports/stage1_gate.md`, `docs/reports/stage2_gate.md`, `docs/reports/stage3_gate.md`, `docs/reports/submission_materials_draft.md`.
- `docs/training_results_overview.md`, `docs/JOURNAL_TARGETS_SCI.md`, `docs/mcp_paper_setup.md`.

## Assets, Data, Tests
- `assets/rag/corpus/*.md`: RAG corpora (medication triage, fall response).
- Tests data: `tests/data/README.md`, `tests/mmwave/data/README.md`.

## Pending or Parked
- `archive/docs_cleanup_2025-12-13/`: corrupted/empty docs moved out (`1.md`, `errors.md`, `improve_module_tweaks_mojibake.md` ← 原 `大创/improve/模块改进.md`, `improve_modules_list_mojibake.md` ← 原 `大创/improve/模块及其改进.md`).
- The above were archived due to encoding issues/emptiness; restore from `archive/docs_cleanup_2025-12-13/` if needed.
