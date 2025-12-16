# PhyCL-Net: Physics-Inspired Contrastive Lightweight Fall Detection

PhyCL-Net is a time-domain, MSPA-free variant of AMSNetV2 for wearable fall detection. This repository now focuses on the reproducible PhyCL-Net LOSO run and the redistributable SisFall subset.

## Repository layout
- `大创/` – training code (`DMC_Net_experiments.py`, models/losses), data placeholder (`data/README.md`), and the retained LOSO artifacts in `outputs/rerun_ablation_no_mspa_final`.
- `scripts/` – analysis/reporting helpers (completeness gate, LOSO analysis, inference benchmarking, paper table/figure exporters).
- `submission/` – manuscript assets plus the SisFall subset zip (`SisFall_subset_data_2025-12-16.zip`) and checksums.
- `docs/` – paper text, figures, tables.
- `logs/analysis/` – generated CSV summaries (safe to overwrite).

## Data and checkpoints (repro path)
1) Fetch large files: `git lfs install && git lfs pull`.
2) Restore data under `大创/data`:
   - Unzip `submission/SisFall_subset_data_2025-12-16.zip` here to create `大创/data/SisFall/{ADL,FALL}`.
   - (Optional) Download KFall, MobiAct, UniMiB_SHAR from their official sources and place them under `大创/data` using the same naming as the original datasets.
3) Checkpoints: PhyCL-Net LOSO (seeds 42/123, best per subject) live in `大创/outputs/rerun_ablation_no_mspa_final/` alongside logs, split stats, and per-fold predictions.

## Environment
- Python 3.10+ and a CUDA-enabled GPU are recommended (CPU is fine for analysis).
- Install dependencies:
  ```bash
  pip install -r requirements.txt
  ```

## Quick evaluation (no training required)
```bash
# Completeness gate for the retained run
python scripts/check_run_completeness.py --runs "No MSPA (fixed)=rerun_ablation_no_mspa_final" --outputs-root 大创/outputs

# Recompute LOSO metrics and significance tests
python scripts/loso_analysis.py --output-dir logs/analysis

# Benchmark inference latency (use --device cuda if available)
python scripts/benchmark_inference.py --experiments "No MSPA (fixed)=rerun_ablation_no_mspa_final" --root 大创/outputs --batches 1,4,8 --ckpt seed42:SA01
```

## Train from scratch (LOSO, SisFall)
```bash
# Ensure SisFall is restored under 大创/data first
python 大创/DMC_Net_experiments.py \
  --dataset sisfall --data-root 大创/data \
  --eval-mode loso --ablation no_mspa \
  --seeds 42 123 --batch-size 16 --epochs 100 \
  --weighted-loss --amp --deterministic \
  --out-dir 大创/outputs/rerun_ablation_no_mspa_repro
```
The same script supports other presets (e.g., `--ablation no_tfcl` or baselines via `--model {lstm,resnet,tcn,inceptiontime,transformer}`).

## Recreate tables and figures
- Paper tables: `python scripts/export_paper_tables.py --outputs-root 大创/outputs --out-dir docs/tables`
- Figures: `python scripts/make_paper_figures.py --outputs-root 大创/outputs --out-dir docs/figures/paper`

## Notes
- Only the PhyCL-Net LOSO artifacts are retained to keep the repo pushable; other runs were pruned.
- Heavy data stays in LFS/zip form; keep using `--outputs-root`/`--root` if you move artifacts.

