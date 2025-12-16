# Repository Guidelines

## Project Structure & Module Organization
- `DMC_Net_experiments.py` is the main entry for training/eval/resume; it owns CLI parsing, dataset dispatch, logging, and checkpointing.
- `models/` contains AMSNetV2 plus attention/spectral blocks inside `models/modules/`; `losses/` holds AMSNetLoss with center/contrastive helpers.
- `data/` keeps raw sensor datasets (SisFall, UniMiB_SHAR, MobiAct, KFall). Preserve the current folder names and relative layout; do not commit new raw files.
- `outputs/` stores run artifacts (`experiment.log`, `experiment_config.yaml`, `summary_results.json`, `ckpt_{best,last}_seed*.pth`, confusion matrices). Prefer per-run subfolders to avoid overwrites.
- `scripts/` offers launch helpers (`train_4090.*`, `watch_and_fix.py`); top-level `auto_*` and `start_*.bat` support ablation/monitor flows. Planning and notes live in root markdowns and `improve/`.

## Build, Test, and Development Commands
- Install dependencies: `pip install -r requirements.txt`.
- Quick sanity run (CPU-friendly): `python DMC_Net_experiments.py --dataset dryrun --profile --epochs 2 --batch-size 4 --out-dir outputs/test_dryrun`.
- Standard SisFall training: `python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model dmc --epochs 100 --batch-size 16 --amp --weighted-loss --out-dir outputs/exp_sisfall_main`.
- Resume or finetune: `python DMC_Net_experiments.py --resume outputs/exp_sisfall_main/ckpt_last_seed42.pth --seeds 42 --out-dir outputs/exp_sisfall_resume`.
- Batch ablations: drive `ablation_queue_manager.py` (see `ABLATION_QUEUE_CONFIG.md`) or use `start_ablation_auto.bat` to launch queued runs.

## Coding Style & Naming Conventions
- Python: 4-space indent; snake_case for functions/vars; PascalCase for classes (`AMSNetV2`, `SisFallDataset`).
- CLI flags stay lowercase kebab-case (`--batch-size`, `--data-root`, `--out-dir`); keep seeds explicit (`--seeds 42`).
- Prefer type hints and short docstrings; route messages through `logging` (via `setup_logging`) instead of `print`.
- Name artifacts consistently (`ckpt_best_seed{seed}_*.pth`, `summary_results.json`) and place new utilities under `scripts/` or the relevant module directory.

## Testing Guidelines
- Run `--dataset dryrun` first to validate loaders, loss wiring, and logging without heavy data.
- For SisFall/other datasets, review `outputs/<run>/experiment.log`, `summary_results.json`, and confusion matrices; verify expected subjects/seeds appear.
- If adding automated tests, use pytest-style files like `test_data_loader.py` and mock or trim fixtures (no raw datasets). Keep CPU/GPU time minimal.
- Reproduce key metrics by pinning seeds and reusing `experiment_config.yaml` from the reference run.

## Commit & Pull Request Guidelines
- Use clear prefixes (`feat:`, `fix:`, `refactor:`, `docs:`, `chore:`); mention dataset/seed when relevant (e.g., `feat: add mspa ablation pipeline (sisfall, seed42)`).
- PRs should include a short summary, linked tasks/issues, key CLI commands run, and before/after metrics or log snippets; attach paths to affected outputs instead of embedding large files.
- Avoid committing raw data or heavy checkpoints; reference their local paths and keep secrets (e.g., `kaggle.json`) out of version control.
