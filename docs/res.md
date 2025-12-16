# Training results overview

Generated: 2025-12-14

## Scope
- Dataset: SisFall; evaluation: LOSO (12 folds).
- Seeds: 42 and 123; legacy tables below are copied from each `summary_results.json` (not the paper single source of truth).
- Source logs live beside each output directory (`experiment.log`); paths below point to the canonical summaries.

## Analysis dependencies
- Install once for analysis/figures: `pip install -r requirements.analysis.txt` (includes threadpoolctl, scikit-learn, scipy, matplotlib).

## Paper-ready artifacts (single source of truth)
- Run analysis from existing outputs: `python scripts/loso_analysis.py --root 大创/outputs --output-dir logs/analysis --with-params`
- Gate ablation claims via audit: `python scripts/audit_ablation_effectiveness.py --outputs-root 大创/outputs --out-dir logs/analysis` (only audit=PASS is allowed in ablation tables)
- Export paper tables: `python scripts/export_paper_tables.py --analysis-dir logs/analysis --out-dir docs/tables` → `docs/tables/paper_main_table.csv`, `docs/tables/paper_safety_table.csv`
- Use AUC from `logs/analysis/confusion_metrics.csv` (`roc_auc_recalc/pr_auc_recalc`) instead of relying on missing/0/NaN fields in `summary_results.json`

## Completed baseline models
| Model | Accuracy (%) | Macro F1 (%) | Sensitivity (%) | Specificity (%) | Results |
| --- | --- | --- | --- | --- | --- |
| AMSNetV2 | 98.04 | 97.98 | 97.67 | 98.30 | `大创/outputs/stage1_amsv2_final/summary_results.json` |
| InceptionTime | 97.91 | 97.85 | 97.82 | 97.97 | `大创/outputs/stage1_inceptiontime_final/summary_results.json` |
| TCN | 97.13 | 97.04 | 96.43 | 97.63 | `大创/outputs/stage1_tcn_final/summary_results.json` |
| Transformer | 95.48 | 95.34 | 94.71 | 96.02 | `大创/outputs/stage1_transformer_final/summary_results.json` |
| ResNet | 95.13 | 94.98 | 94.41 | 95.64 | `大创/outputs/stage1_resnet_final/summary_results.json` |
| LSTM | 95.02 | 94.86 | 94.35 | 95.50 | `大创/outputs/stage1_lstm_final/summary_results.json` |

## Ablation runs (audit required)
Note: `ablation_*` directory names do not guarantee the modules were actually toggled; use `logs/analysis/ablation_audit.md` before writing any ablation claims.
| Ablation | Accuracy (%) | Macro F1 (%) | Sensitivity (%) | Specificity (%) | Results |
| --- | --- | --- | --- | --- | --- |
| Time-only | 98.49 | 98.45 | 98.37 | 98.57 | `大创/outputs/ablation_time_only/summary_results.json` |
| No MSPA | 98.24 | 98.19 | 97.99 | 98.42 | `大创/outputs/ablation_no_mspa/summary_results.json` |
| No FAA | 98.24 | 98.19 | 97.90 | 98.48 | `大创/outputs/ablation_no_faa/summary_results.json` |
| No DKS | 98.22 | 98.18 | 98.01 | 98.38 | `大创/outputs/ablation_no_dks/summary_results.json` |
| No TFCL | 97.96 | 97.90 | 97.89 | 98.01 | `大创/outputs/ablation_no_tfcl/summary_results.json` |
| Frequency-only | 98.30 | 98.26 | 98.08 | 98.47 | `大创/outputs/ablation_freq_only/summary_results.json` |
