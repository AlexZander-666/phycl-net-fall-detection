# MCP & tooling setup for SCI paper generation (AMSNetV2)

## Goals
- Run MCP against the local project (`/mnt/data/大创`) and docs (`/mnt/data/docs`) to produce figures/tables/report, then package an Overleaf-ready ZIP.
- Avoid large artifacts (checkpoints/outputs) in upload bundles; keep manual Overleaf upload in the loop.

## What is configured
- `docs/config.toml`
  - `mcp.server`: defaults to `paper-mcp.local:443`, token auth from `MCP_API_TOKEN`. Change `host/port/tls/auth_*` to match your MCP deployment.
  - `connectors.git`: points to the local working copy `/mnt/data/大创` (update if you add a remote).
  - `connectors.artifacts`: `/mnt/data` as root (docs + outputs).
  - `connectors.reference_manager`: `/mnt/data/docs/references.bib`.
  - `[paths]` documents expected roots and outputs.
  - Shell executor allows the commands required by packaging (`zip/unzip/find/sed/du/rsync/tar/git` etc.).
- `docs/codex_tasks.yml`
  - Sync local repo/docs, extract metrics, run stats, generate figures, build markdown report, and call `pack_overleaf_zip`.
  - Packages release bundle with manifest and Overleaf zip; submission bundle includes the zip.
- Packaging scripts
  - `docs/scripts/pack_overleaf_zip.sh` (primary): stages paper/docs, figures/tables, references, report/summary, writes manifest with git short hash, excludes checkpoints/outputs/git/venv/node_modules/logs, emits `/workspace/artifacts/overleaf_upload.zip`.
  - `docs/scripts/pack_overleaf_zip.py` (optional Python variant) with similar behavior.

## What you still need to fill
- MCP credentials & notifications: set `mcp.server.host/port/tls/auth_method/auth_token_env` appropriately and fill `notifications.slack_webhook`.
- References: replace the placeholder in `docs/references.bib` with real citations.
- LaTeX sources: if you want a PDF workflow, add `paper/` with `main.tex`, figures, and `references.bib`, then add a LaTeX compile task to `docs/codex_tasks.yml` before packaging.
- Remote git (optional): update `connectors.git.repo_url` if you push to a remote.
- Zenodo (optional): wire an uploader in `upload_zenodo` and set `ZENODO_TOKEN`.

## Run (typical)
1) Mount the host root containing `docs` and `大创` to `/mnt/data` (or override `DATA_ROOT/PROJECT_SUBDIR/DOCS_SUBDIR`).
2) Execute up to packaging:  
   `codex run --mcp paper-mcp --task-file docs/codex_tasks.yml --task-id sync_local_artifacts,evidence_extraction,run_statistics,generate_figures,build_report,pack_overleaf_zip`
3) Upload `/workspace/artifacts/overleaf_upload.zip` to Overleaf (“Upload → Replace project files”). Release bundle + manifest are in `/workspace/release_bundle/`.

## Quick checks
- Files exist: `/mnt/data/docs/TRAINING_RESULTS_SUMMARY.md`, `/mnt/data/docs/references.bib`, `/mnt/data/大创/outputs`.
- Scripts executable: `chmod +x docs/scripts/pack_overleaf_zip.sh`.
- Shell executor has `zip`/`unzip`/`tar`/`git` available (already whitelisted in `config.toml`).
