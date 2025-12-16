# AMSNetV2 configuration alignment

## Issues found
- `docs/config.toml` pointed the git connector at an unrelated repo, and default paths for summaries, figures, tables, supplementary data, and references were aimed at non-existent `/mnt/data/*` locations.
- The project had no `references.bib` or figure/table/supplementary directories, so the default paths could not resolve.
- `docs/codex_tasks.yml` tried to clone a remote repo, copy `/mnt/data/outputs` and `/mnt/data/TRAINING_RESULTS_SUMMARY.md` (neither exists at those paths), call a missing `scripts/generate_figures.py`, and run a LaTeX build even though no LaTeX project exists. Later tasks expected a PDF that cannot be produced.
- MCP/server credentials and notification hooks in `config.toml` remain placeholders.

## Fixes applied
- Updated `docs/config.toml` to use local paths (`/mnt/data/docs/*`, `/mnt/data/大创/outputs`), added a `[paths]` block documenting the actual layout, and created `docs/figures`, `docs/tables`, `docs/supplementary`, and `docs/references.bib` to match those defaults.
- Rewrote `docs/codex_tasks.yml` to sync the local project (`DATA_ROOT/大创`) and docs into `/workspace`, extract metrics from `TRAINING_RESULTS_SUMMARY.md`, compute a CI, generate a metrics figure (with a text fallback), build a markdown report instead of LaTeX, and package everything into a release bundle with a manifest.
- Added `docs/scripts/pack_overleaf_zip.sh` plus a `pack_overleaf_zip` task that builds `/workspace/artifacts/overleaf_upload.zip` for Overleaf upload (excludes outputs, checkpoints, git/venv/node_modules).
- Kept optional plagiarism and Zenodo steps but aligned packaging and submission to the new markdown report output.

## How to use
1) Mount the host root containing `docs` and `大创` to `/mnt/data` (or override `DATA_ROOT`, `PROJECT_SUBDIR`, `DOCS_SUBDIR` in the task file/env).  
2) Run `codex run --mcp paper-mcp --task-file docs/codex_tasks.yml`.  
3) Key outputs land in `/workspace/artifacts` (evidence JSON, stat results, figures, `amsnetv2_report.md`, `overleaf_upload.zip`, copied `outputs/`), with the bundled archive and manifest under `/workspace/release_bundle`.

## Still needed from you
- Fill MCP server host/auth values and `notifications.slack_webhook` in `docs/config.toml`.
- Replace the placeholder entry in `docs/references.bib` with real citations.
- Update `connectors.git.repo_url` if you add a real git remote or initialize the working copy as a repo.
- Swap in real figures and, if a paper PDF is required, add a LaTeX project and reintroduce a LaTeX build step to the task file.
- If you need the Python packer variant, mirror `docs/scripts/pack_overleaf_zip.sh` as a Python script and point the task to it.
