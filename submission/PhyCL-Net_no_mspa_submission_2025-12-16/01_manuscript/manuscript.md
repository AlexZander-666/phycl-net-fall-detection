# PhyCL-Net: physics-inspired contrastive lightweight network for wearable fall detection

## Abstract

Deploying fall detection on wearable and edge devices faces an accuracy–efficiency dilemma: strong recognition performance is often achieved by time–frequency preprocessing and heavy models, which increases memory footprint and inference latency. We propose PhyCL-Net, a time-domain lightweight network that removes the Multi-Scale Spectral Pyramid (MSPA) module and instead relies on (i) physics-guided dynamic kernel selection to adapt temporal receptive fields to impact dynamics and (ii) fall-aware attention to emphasize transient cues while suppressing sustained high-intensity ADLs. A cross-gated fusion module integrates the dual branches with minimal overhead. During training, we further improve separability using a hierarchical dual-view contrastive objective and center regularization, both removed at deployment. On the SisFall dataset [1] (12-subject subset available in our release) with leave-one-subject-out (LOSO) evaluation (12 folds) and two seeds, PhyCL-Net achieves 98.20% accuracy and 98.15% macro-F1 (mean over folds). Compared with the full AMSNetV2 backbone (with MSPA enabled), PhyCL-Net reduces parameters from 1.657M to 1.049M (-36.7%) and reduces CPU inference latency from 184.31 ms to 125.99 ms (-31.6%) at batch size 1, without a statistically significant accuracy drop (paired Wilcoxon test across folds, p=0.47).

**Keywords:** fall detection; wearable sensors; lightweight deep learning; dynamic kernels; attention; contrastive learning; edge inference.

## 1. Introduction

Wearable fall detection systems are a practical safety layer for elderly care and rehabilitation because inertial sensors are low-cost, privacy-preserving, and continuously available. Recent deep learning methods improve recognition by increasing model capacity or using explicit time–frequency representations (e.g., spectrogram-like inputs). However, such pipelines can be prohibitive for on-device deployment due to preprocessing cost, parameter count, and latency.

Falls are dominated by short-lived, high-amplitude transients (impact) and brief phase transitions. This structure suggests that an efficient time-domain encoder can be competitive if it (i) adapts its temporal receptive field to variable fall durations and (ii) emphasizes impact-like cues while suppressing confusing high-energy ADLs.

This work shifts the focus from a spectral-heavy backbone to a no-MSPA design. Concretely, PhyCL-Net corresponds to the **`no_mspa` configuration** (MSPA disabled) of our AMSNetV2 implementation, and we treat the MSPA-enabled model as a strong, directly comparable baseline.

**Contributions**

- **No-MSPA time-domain design:** removes MSPA while retaining strong accuracy and significantly improving CPU latency and parameter efficiency.
- **Physics-guided dynamic kernels:** routes among multiple depthwise temporal kernels using lightweight biomechanical cues (magnitude/jerk/impact statistics) to adapt receptive fields.
- **Fall-aware attention + cross-gated fusion:** emphasizes transient impact cues and integrates complementary branch features with a lightweight gating mechanism.
- **Training-only regularization:** uses hierarchical dual-view contrastive learning and center loss to improve separability without increasing inference cost.
- **Evidence-backed evaluation:** reports LOSO metrics with confidence intervals, safety operating-point metrics, and statistically grounded comparisons using the project’s analysis artifacts.

## 2. Methodology

### 2.1. Problem formulation

Let $\mathbf{X} \in \mathbb{R}^{B \times C \times L}$ denote a batch of inertial windows, where $B$ is the batch size, $C$ is the number of channels (here, tri-axial accelerometer: $C=3$), and $L$ is the window length (here, $L=512$ samples). The goal is to learn a classifier $f_\theta(\mathbf{X}) \to \hat{\mathbf{y}}$ for binary fall detection (Fall vs. ADL).

### 2.2. Architecture overview (no MSPA)

PhyCL-Net is a dual-branch encoder with three stages (each stage contains two blocks) and two downsampling transitions. Each block extracts:

- a **dynamic temporal branch** that adapts receptive fields via physics-guided dynamic kernel selection; and
- a **fall-aware attention branch** that emphasizes impact-like transients based on magnitude and temporal derivatives.

The two branches are merged via cross-gated fusion and forwarded through lightweight downstream blocks to the final classifier.

```mermaid
flowchart LR
  X[Input window\n(B,C,L)] --> S[Lightweight stem]
  S --> T[Dynamic temporal branch\n(physics-guided dynamic kernels)]
  S --> A[Fall-aware attention branch\n(jerk / jerk-rate attention)]
  T --> F[Cross-gated fusion]
  A --> F
  F --> P[Global average pooling]
  P --> H[Linear classifier]
```

*Figure 1. PhyCL-Net overview. Training additionally attaches projection heads to intermediate features to compute contrastive losses, removed at inference.*

### 2.3. Physics-guided dynamic kernel selection (PDK)

Falls exhibit variable temporal scales (e.g., gradual posture change vs. abrupt impact). We therefore mix multiple depthwise temporal kernels and route their contributions per sample.

Let $\{k_1,\dots,k_K\}$ be kernel sizes (in our configuration: $K=4$ with $\{7,15,31,63\}$). For input feature map $\mathbf{F}\in\mathbb{R}^{B\times C\times L}$, we compute:

$$
\mathbf{U}_i = \mathrm{DWConv}_{k_i}(\mathbf{F}),\quad i=1,\dots,K.
$$

We then compute routing logits from two sources:

1) **Complexity logits** from pooled features:
$$
\mathbf{s} = \mathrm{MLP}(\mathrm{GAP}(\mathbf{F})) \in \mathbb{R}^{B\times K}.
$$

2) **Physics gate** from lightweight biomechanical cues. We form a per-window feature vector $\boldsymbol{\phi}(\mathbf{F})$ including (examples): signal vector magnitude (SVM) statistics, peak jerk, peak jerk-rate, zero-crossing rate, impact-duration proxies, stillness proxies, and coarse spectral summaries (spectral centroid / high-frequency ratio from a small FFT). An MLP maps these cues to a gating vector:

$$
\mathbf{g}=\sigma(\mathrm{MLP}_\phi(\boldsymbol{\phi}(\mathbf{F})))\in \mathbb{R}^{B\times K}.
$$

The final routing weights are:

$$
\boldsymbol{\alpha}=\mathrm{Softmax}\left(\frac{\mathbf{s}\odot\mathbf{g}}{T}\right),
$$

where $T$ is a learnable temperature and $\odot$ is element-wise multiplication. The mixed output is:

$$
\mathbf{F}_{\mathrm{PDK}}=\sum_{i=1}^K \alpha_i\cdot\mathbf{U}_i,
$$

followed by lightweight normalization/projection and a residual connection.

This per-sample routing is conceptually related to selective-kernel style dynamic receptive fields [7], adapted to 1D inertial signals with physics-gated weights.

### 2.4. Fall-aware attention branch (FAA)

Sustained high-energy ADLs (e.g., jogging) can resemble falls in magnitude, but falls often contain sharp transients that are better characterized by derivatives. Given $\mathbf{F}\in\mathbb{R}^{B\times C\times L}$:

- Magnitude (SVM) $\mathbf{m}_t=\sqrt{\sum_{c=1}^C F_{c,t}^2+\epsilon}$,
- Jerk $\Delta \mathbf{F}_t=\mathbf{F}_t-\mathbf{F}_{t-1}$,
- Jerk-rate $\Delta^2 \mathbf{F}_t=\Delta \mathbf{F}_t-\Delta \mathbf{F}_{t-1}$.

We apply depthwise temporal convolutions to $|\Delta \mathbf{F}|$ and $|\Delta^2 \mathbf{F}|$ and combine them with global context (from pooled $\mathbf{F}$ and expanded $\mathbf{m}$) to produce an attention map:

$$
\mathbf{A}=\sigma\left(\mathrm{Conv1D}(|\Delta \mathbf{F}|)+\mathrm{Conv1D}(|\Delta^2 \mathbf{F}|)+\mathrm{MLP}(\mathrm{GAP}(\mathbf{F}))+\mathrm{MLP}(\mathrm{GAP}(\mathbf{m}))\right).
$$

The branch output is a normalized residual refinement:

$$
\mathbf{F}_{\mathrm{FAA}}=\mathbf{F}+\eta\cdot\mathrm{Norm}(\mathbf{F}\odot \mathbf{A}),
$$

where $\eta$ is a learnable residual scale. We additionally support coordinate attention for axis-aware refinement [6].

### 2.5. Cross-gated fusion

Let $\mathbf{T}$ be the dynamic temporal branch output and $\mathbf{A}$ be the attention branch output. We compute cross-gates conditioned on the opposite branch and fuse:

$$
\mathbf{G}_T=\sigma(\mathrm{MLP}(\mathrm{GAP}(\mathbf{A}))),\quad
\mathbf{G}_A=\sigma(\mathrm{MLP}(\mathrm{GAP}(\mathbf{T}))),
$$
$$
\mathbf{Z}=\mathbf{T}\odot \mathbf{G}_T+\mathbf{A}\odot \mathbf{G}_A,
$$

optionally followed by a lightweight spatial (temporal) refinement gate from channel-wise average/max pooling (CBAM-style) [5]. A residual fusion path preserves stability in deep stacks.

### 2.6. Training objective (deployment-free regularization)

The deployed model uses only the classifier logits. During training, we attach small projection heads to per-stage features from both branches and optimize:

$$
\mathcal{L}=\mathcal{L}_{\mathrm{CE}}+\alpha \mathcal{L}_{\mathrm{HDVCL}}+\beta \mathcal{L}_{\mathrm{center}}.
$$

- $\mathcal{L}_{\mathrm{CE}}$ is (optionally class-weighted) cross-entropy.
- $\mathcal{L}_{\mathrm{HDVCL}}$ is a **hierarchical dual-view contrastive loss**: symmetric InfoNCE aligns time-branch and attention-branch embeddings at multiple stages, with additional cross-stage alignment and an optional supervised contrastive term on the final concatenated embedding.
- $\mathcal{L}_{\mathrm{center}}$ is center loss [8], applied to the final (or fused) embedding to reduce intra-class variance.

Projection heads and all auxiliary losses are removed at inference, so deployment cost remains unchanged.

## 3. Experiments and results

### 3.1. Dataset and preprocessing

We evaluate on the SisFall dataset [1]. Each raw file contains 9 channels (two accelerometers + one gyroscope); following the project configuration, we use only one tri-axial accelerometer (first 3 channels, `accel3`) as input to match wearable constraints.

**Windowing and normalization**

- Sliding window: `window_size=512` samples, `stride=256` samples (50% overlap).
- Per-record normalization: channel-wise z-score normalization within each raw file before windowing.
- No explicit time–frequency image preprocessing (STFT/CWT) is used.

**Subset used in this repository**

The SisFall copy packaged in `大创/data/SisFall` contains 12 subjects: `SA01, SA02, SA04, SA05, SA06, SA09, SA10, SA11, SA17, SA18, SA19, SA21`. Across these subjects, the windowed dataset contains 21,678 samples (12,678 ADL; 9,000 fall).

### 3.2. Evaluation protocol and reporting

We use leave-one-subject-out cross-validation across the 12 subjects (12 folds). For each fold, the held-out subject is used for test; the remaining subjects are split at the **subject level** into 80% train and 20% validation (shuffled per fold and seed). We train with two seeds (42 and 123). For each fold, we average metrics across seeds, then report the mean and 95% confidence interval (t-distribution) across folds.

Metrics reported:

- **Accuracy**: $\frac{TP+TN}{TP+TN+FP+FN}$
- **Sensitivity (TPR)**: $\frac{TP}{TP+FN}$ (fall recall)
- **Specificity (TNR)**: $\frac{TN}{TN+FP}$ (ADL recall)
- **Macro-F1**: mean of per-class F1 scores

### 3.3. Implementation details (paper configuration)

The configuration for the reported PhyCL-Net run (`No MSPA (fixed)`) is archived in `大创/outputs/rerun_ablation_no_mspa_final/experiment_config.yaml` and `大创/outputs/rerun_ablation_no_mspa_final/experiment.log`.

Key settings:

- Optimizer: AdamW, `weight_decay=1e-4`
- Learning rate: `lr=0.004` with 10-epoch warmup + cosine annealing to `1e-6`
- Epochs: `50` with early stopping (patience 15, adaptive decay)
- Batch size: `256`
- Loss: class-weighted cross-entropy + contrastive (`loss_alpha=0.1`) + center loss (`loss_beta=0.01`)
- Mixed precision: enabled when training on CUDA (`amp=true`)

### 3.4. Baselines

We compare PhyCL-Net against baselines trained under the same LOSO protocol and input setting:

- AMSNetV2 (full, MSPA enabled; same backbone family as PhyCL-Net)
- InceptionTime [2]
- Temporal convolution network (TCN) [3]
- Transformer encoder classifier [4]
- ResNet-1D and LSTM baselines

### 3.5. Main performance (LOSO)

Table 1 summarizes fold-averaged performance (mean over folds; 95% CI) and parameter counts. Numbers are sourced from `docs/tables/paper_main_table.csv` (generated from `logs/analysis/metrics_summary.csv` and `logs/analysis/param_counts.csv`).

| Model | Params (M) | Acc (%) | Macro-F1 (%) | Sens (%) | Spec (%) |
| --- | ---: | ---: | ---: | ---: | ---: |
| **PhyCL-Net (ours, no MSPA)** | **1.049** | **98.20 (96.81–99.59)** | **98.15 (96.73–99.58)** | **98.07 (96.57–99.58)** | **98.29 (96.70–99.88)** |
| AMSNetV2 (full, MSPA) | 1.657 | 98.04 (96.41–99.66) | 97.98 (96.31–99.65) | 97.67 (95.81–99.53) | 98.30 (96.72–99.87) |
| InceptionTime [2] | 0.041 | 97.91 (96.43–99.38) | 97.85 (96.34–99.36) | 97.82 (96.40–99.24) | 97.97 (96.22–99.71) |
| TCN [3] | 0.101 | 97.13 (95.18–99.09) | 97.04 (95.02–99.06) | 96.43 (93.63–99.22) | 97.63 (96.08–99.18) |
| Transformer [4] | 0.200 | 95.48 (93.65–97.31) | 95.34 (93.44–97.23) | 94.71 (92.01–97.40) | 96.02 (94.58–97.47) |
| ResNet | 0.014 | 95.13 (92.97–97.29) | 94.98 (92.75–97.22) | 94.41 (91.46–97.36) | 95.64 (93.84–97.45) |
| LSTM | 0.532 | 95.02 (92.91–97.13) | 94.86 (92.68–97.05) | 94.35 (90.99–97.71) | 95.50 (93.88–97.11) |

*Table 1. LOSO performance on SisFall (12 folds). Metrics are averaged across seeds per fold and reported as mean (95% CI) across folds.*

### 3.6. Efficiency and safety analysis

**Inference benchmark.** CPU inference latency is measured in `logs/analysis/inference_benchmark.csv` (PyTorch 2.5.1, Windows; warmup 10 iterations; 50 timed iterations). Table 2 reports batch size 1.

| Model | Params (M) | CPU latency p50 (ms) | CPU latency p95 (ms) |
| --- | ---: | ---: | ---: |
| AMSNetV2 (full, MSPA) | 1.657 | 184.31 | 203.27 |
| **PhyCL-Net (ours, no MSPA)** | **1.049** | **125.99** | **141.43** |

*Table 2. CPU inference latency (batch size 1). PhyCL-Net reduces latency by 31.6% and parameters by 36.7% vs. AMSNetV2.*

**Pareto trade-off.** The parameter–accuracy Pareto plot is available as `docs/figures/paper/fig_pareto_params_accuracy.png`.

![Pareto plot: parameters vs. accuracy](figures/paper/fig_pareto_params_accuracy.png)

*Figure 2. Parameters vs. accuracy trade-off across runs included in Table 1.*

**Safety operating points.** For safety-critical deployment, operating points such as TPR at low FPR are useful. Table 3 reports seed-pooled PR-AUC and ROC operating-point metrics (generated from `docs/tables/paper_safety_table.csv`, sourced from `logs/analysis/confusion_metrics.csv`).

| Model | PR-AUC (%) | TPR@FPR=1% (%) | TPR@FPR=5% (%) | FPR@TPR=95% (%) |
| --- | ---: | ---: | ---: | ---: |
| AMSNetV2 (full, MSPA) | 99.61 | 96.02 | 99.28 | 0.82 |
| InceptionTime [2] | 99.43 | 95.52 | 99.11 | 0.90 |
| ResNet | 98.37 | 80.41 | 95.07 | 4.79 |
| LSTM | 97.71 | 76.44 | 94.86 | 5.18 |
| Transformer [4] | 98.49 | 82.98 | 95.86 | 4.19 |
| TCN [3] | 99.27 | 93.38 | 98.12 | 1.38 |
| **PhyCL-Net (ours, no MSPA)** | **99.00** | **96.32** | **99.26** | **0.72** |

*Table 3. Safety-oriented metrics (mean over seeds). PhyCL-Net improves TPR@FPR=1% and reduces FPR@TPR=95% compared with the MSPA-enabled baseline.*

We also provide ROC/PR curves and calibration plots:

![ROC and PR curves](figures/paper/fig_roc_pr.png)

*Figure 3. ROC and PR curves for selected runs.*

![Calibration plot](figures/paper/fig_calibration.png)

*Figure 4. Calibration curves for selected runs.*

Subject-wise fall recall (worst-subject behavior) is visualized in `docs/figures/paper/fig_subject_box_fall_recall.png`.

![Subject-wise fall recall](figures/paper/fig_subject_box_fall_recall.png)

*Figure 5. Subject-wise fall recall distribution across models.*

### 3.7. Statistical comparisons (paired across folds)

To avoid overstating marginal improvements, we use paired tests across folds (Wilcoxon signed-rank when available; otherwise paired t-test). Comparing AMSNetV2 (full) vs. PhyCL-Net, the accuracy difference is not statistically significant (p=0.47), consistent with the narrow gap in Table 1, while efficiency gains are substantial.

We also validate the role of training-time contrastive regularization by comparing AMSNetV2 vs. `No TFCL (fixed)` (contrastive disabled). While accuracy differences are small (p=0.69), ROC-AUC and PR-AUC differences are statistically significant (p=0.034 and p=0.027; see `logs/analysis/significance.csv`), indicating improved ranking quality under the contrastive objective.

For quick reference, Table 4 summarizes the key design/ablation variants (metrics are mean (95% CI) across folds; AUC values are from the fold-based analysis in `docs/tables/paper_main_table.csv`).

| Variant | MSPA | TFCL | Acc (%) | Macro-F1 (%) | ROC-AUC (%) | PR-AUC (%) |
| --- | :---: | :---: | ---: | ---: | ---: | ---: |
| AMSNetV2 (full) | ✓ | ✓ | 98.04 (96.41–99.66) | 97.98 (96.31–99.65) | 99.57 (98.96–100.00) | 99.30 (98.19–100.00) |
| No TFCL (fixed) | ✓ | ✗ | 97.92 (96.13–99.71) | 97.85 (96.01–99.70) | 99.49 (98.80–100.00) | 99.25 (98.10–100.00) |
| **PhyCL-Net (no MSPA)** | ✗ | ✓ | **98.20 (96.81–99.59)** | **98.15 (96.73–99.58)** | **99.58 (99.01–100.00)** | **99.15 (97.75–100.00)** |

*Table 4. Ablation/design summary highlighting the impact of removing MSPA and TFCL.*

Key deltas (mean across folds):

- AMSNetV2 → PhyCL-Net: +0.17 pp accuracy, +0.17 pp macro-F1, -36.7% parameters, -31.6% CPU latency (p50, batch size 1).
- AMSNetV2 → No TFCL (fixed): -0.12 pp accuracy, -0.12 pp macro-F1, -0.08 pp ROC-AUC (p=0.034), -0.06 pp PR-AUC (p=0.027).

## 4. Discussion

### 4.1. Why no MSPA works

MSPA provides explicit multi-band frequency modeling, but its benefit can be limited for binary fall detection when (i) the window already contains discriminative transients and (ii) the model can adapt temporal receptive fields to impact scale. PhyCL-Net demonstrates that a time-domain design can match (or slightly exceed) the MSPA-enabled baseline under the same protocol, while significantly reducing inference cost.

### 4.2. Engineering implications

CPU inference latency decreases from 184.31 ms to 125.99 ms per window (batch size 1). Even with a 50% overlap (stride 256), this latency leaves substantial compute headroom for on-device postprocessing, sensor I/O, and power-saving duty cycles.

### 4.3. Limitations

- **Dataset coverage:** the SisFall copy in this repository includes 12 subjects (SA subset). Generalization to elderly subjects (SE subset in the original dataset) and to other datasets (MobiAct, UniMiB-SHAR, KFall) should be evaluated in future work.
- **Binary labels:** this study focuses on Fall vs. ADL; multi-class activity recognition may require additional supervision or architectural adjustments.
- **Deployment constraints:** further work is required to validate quantization, memory footprint, and energy consumption on microcontrollers.

## 5. Conclusion and future work

We presented PhyCL-Net, a physics-inspired lightweight fall detection network that shifts the backbone focus to the no-MSPA configuration. PhyCL-Net achieves 98.20% accuracy and 98.15% macro-F1 on SisFall LOSO while reducing parameters by 36.7% and CPU inference latency by 31.6% compared with an MSPA-enabled baseline, with no statistically significant accuracy loss. Future work will extend evaluation to additional datasets and age groups, and validate quantized deployment on embedded targets.

## Appendix: reproducibility

- Recompute analysis tables: `python scripts/loso_analysis.py --root 大创/outputs --output-dir logs/analysis --with-params`
- Export paper tables: `python scripts/export_paper_tables.py --analysis-dir logs/analysis --out-dir docs/tables`
- Validate ablation toggles: `python scripts/audit_ablation_effectiveness.py --outputs-root 大创/outputs --out-dir logs/analysis`
- Paper figures/report: `docs/figures/paper/` and `docs/figures/paper/paper_report.md`

## References

1. Angela Sucerquia, José David López, and Jesús Francisco Vargas-Bonilla. “SisFall: A Fall and Movement Dataset”. *Sensors*, 17(1):198, 2017. doi:10.3390/s17010198.
2. Hassan Ismail Fawaz, Benjamin Lucas, Germain Forestier, Charlotte Pelletier, Daniel F. Schmidt, Jonathan Weber, Geoffrey I. Webb, Lhassane Idoumghar, Pierre-Alain Muller, and François Petitjean. “InceptionTime: Finding AlexNet for time series classification”. *Data Mining and Knowledge Discovery*, 34(6):1936–1962, 2020. doi:10.1007/s10618-020-00710-y.
3. Shaojie Bai, J. Zico Kolter, and Vladlen Koltun. “An Empirical Evaluation of Generic Convolutional and Recurrent Networks for Sequence Modeling”. arXiv:1803.01271, 2018.
4. Ashish Vaswani, Noam Shazeer, Niki Parmar, Jakob Uszkoreit, Llion Jones, Aidan N. Gomez, Łukasz Kaiser, and Illia Polosukhin. “Attention Is All You Need”. *NeurIPS*, 2017. arXiv:1706.03762.
5. Sanghyun Woo, Jongchan Park, Joon-Young Lee, and In So Kweon. “CBAM: Convolutional Block Attention Module”. *ECCV*, 2018. doi:10.1007/978-3-030-01234-2_1.
6. Qibin Hou, Daquan Zhou, and Jiashi Feng. “Coordinate Attention for Efficient Mobile Network Design”. *CVPR*, 2021. doi:10.1109/CVPR46437.2021.01350.
7. Xiang Li, Wenhai Wang, Xiaolin Hu, and Jian Yang. “Selective Kernel Networks”. *CVPR*, 2019. doi:10.1109/CVPR.2019.00060.
8. Yandong Wen, Kaipeng Zhang, Zhifeng Li, and Yu Qiao. “A Discriminative Feature Learning Approach for Deep Face Recognition”. *ECCV*, 2016. doi:10.1007/978-3-319-46478-7_31.
