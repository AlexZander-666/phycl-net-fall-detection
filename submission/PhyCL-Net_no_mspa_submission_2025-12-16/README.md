# PhyCL-Net (no_mspa) submission package

This folder collects the manuscript source, paper figures/tables, and the analysis artifacts that back the reported results for the **`no_mspa`** model (PhyCL-Net).

## What to upload to the journal system

- Manuscript source: `01_manuscript/manuscript.md`
- References (BibTeX): `01_manuscript/references.bib`
- Figures (separate files): `02_figures/*.png`
- Tables (CSV + LaTeX): `03_tables/*`
- Supporting analysis (CSV/MD): `04_analysis_artifacts/*`

## Reproducibility items

- No-MSPA run config: `05_reproducibility/configs/experiment_config_no_mspa.yaml`
- Scripts used to generate tables/figures: `05_reproducibility/scripts/*`
- Environment pins: `05_reproducibility/requirements_*.txt`

## Notes

- The SisFall data included in this project is a **12-subject subset** (see the manuscript and `05_reproducibility/configs/experiment_config_no_mspa.yaml`).
- If the journal requires DOCX/PDF, convert `01_manuscript/manuscript.md` using your preferred tool (e.g., Typora / VS Code + Markdown PDF).

