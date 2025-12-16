# Stage 2 Training Plan

**Date**: 2025-12-07
**Status**: Draft - Based on Stage 1 Results
**Context**: Stage 1 (ResNet, LSTM, AMSNetV2) running successfully with full LOSO validation

---

## Stage 1 Summary (In Progress)

### Current Status
- **ResNet**: Fold SA01 COMPLETED (Val_F1: 0.9384, Test Acc: 94.08%) ✓
- **LSTM**: Training Fold SA01, Epoch 3/50 (Val_F1: 0.8846) 🔄
- **AMSNetV2**: Initializing Fold SA01 🔄

### Key Findings
1. **Manual F1 calculation working correctly** ✓
2. **ResNet shows excellent performance** (>93% F1, >94% accuracy)
3. **Training speed**: ~5 min/fold for ResNet @ 50 epochs
4. **Full LOSO is feasible** (12 folds × 2 seeds × 50 epochs ≈ 2-4 hours per model)

### Estimated Stage 1 Completion
- **ResNet**: ~2 hours (fast convergence)
- **LSTM**: ~3 hours (moderate speed)
- **AMSNetV2**: ~6 hours (larger model, TFCL overhead)
- **Total**: ~6-8 hours (parallel execution)

---

## Stage 2: Ablation Studies & Hyperparameter Optimization

### Objective
Systematically evaluate AMSNetV2 architectural components and identify optimal configurations for SCI paper publication.

### 2.1 Core Ablation Studies (Priority 1)

**Purpose**: Validate each architectural component's contribution to performance.

#### Ablation Configuration
- **Base Model**: AMSNetV2 (full configuration from Stage 1)
- **Evaluation**: LOSO (12 folds)
- **Seeds**: 3 seeds (42, 123, 456) for statistical significance
- **Epochs**: 50 per fold

#### Ablation Variants
| Variant | Description | Command Flag | Expected Impact |
|---------|-------------|--------------|-----------------|
| **Baseline** | Full AMSNetV2 (all components enabled) | None | Best performance (target: >92% F1) |
| **No DKS** | Disable Dynamic Kernel Selection | `--ablation dks:False` | -2~4% F1 (lose adaptive receptive fields) |
| **No FAA** | Disable Fall-Aware Attention | `--ablation faa:False` | -1~3% F1 (lose physics-based attention) |
| **No MSPA** | Disable Multi-Scale Spectral Pyramid | `--ablation mspa:False` | -1~2% F1 (lose frequency band analysis) |
| **No TFCL** | Disable Time-Frequency Contrastive Loss | Remove `--use-tfcl` | -0.5~2% F1 (lose alignment regularization) |
| **Time-Only** | Remove frequency branch | `--ablation freq_only` | -3~5% F1 (single-stream degradation) |
| **Freq-Only** | Remove time branch | `--ablation time_only` | -4~6% F1 (single-stream degradation) |

#### Commands
```bash
# Baseline (Full Model)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/ablation_baseline

# No DKS
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --ablation dks:False --out-dir ./outputs/ablation_no_dks

# No FAA
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --ablation faa:False --out-dir ./outputs/ablation_no_faa

# No MSPA
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --ablation mspa:False --out-dir ./outputs/ablation_no_mspa

# No TFCL
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss \
  --out-dir ./outputs/ablation_no_tfcl

# Time-Only (No Frequency Branch)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --ablation freq_only --out-dir ./outputs/ablation_time_only

# Freq-Only (No Time Branch)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --ablation time_only --out-dir ./outputs/ablation_freq_only
```

**Estimated Runtime**: 7 variants × 6 hours = ~42 hours (can run 2-3 in parallel)

---

### 2.2 Frequency Method Comparison (Priority 2)

**Purpose**: Evaluate different frequency encoding methods for spectral analysis.

#### Variants
| Method | Description | Command Flag | Expected Characteristics |
|--------|-------------|--------------|--------------------------|
| **FFT** | Fast Fourier Transform (default) | `--freq-method fft` | Fast, good for global frequency patterns |
| **STFT** | Short-Time Fourier Transform | `--freq-method stft` | Better temporal resolution, moderate speed |
| **CWT** | Continuous Wavelet Transform | `--freq-method cwt` | Best time-frequency resolution, slowest |

#### Commands
```bash
# FFT (Baseline, already in Stage 1)
# STFT
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --freq-method stft --out-dir ./outputs/freq_stft

# CWT
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --freq-method cwt --out-dir ./outputs/freq_cwt
```

**Estimated Runtime**: 2 variants × 6 hours = ~12 hours

---

### 2.3 Attention Mechanism Comparison (Priority 3)

**Purpose**: Identify optimal attention modules for each branch.

#### Attention Modules Available
- `none`: No attention (baseline)
- `eca`: Efficient Channel Attention
- `cbam`: Convolutional Block Attention Module
- `ema`: Efficient Multi-scale Attention
- `ca`: Coordinate Attention
- `simam`: Simple Parameter-free Attention Module

#### Key Comparisons
```bash
# Time Branch Attention
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --attn-time eca --out-dir ./outputs/attn_time_eca

# Frequency Branch Attention
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --attn-freq cbam --out-dir ./outputs/attn_freq_cbam

# Fusion Attention
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 16 --amp --weighted-loss --use-tfcl \
  --attn-fuse ema --out-dir ./outputs/attn_fuse_ema
```

**Estimated Runtime**: 3 variants × 6 hours = ~18 hours (optional, lower priority)

---

### 2.4 Hyperparameter Grid Search (Priority 4)

**Purpose**: Optimize key hyperparameters for maximum performance.

#### Parameters to Tune
| Parameter | Current | Candidates | Impact |
|-----------|---------|------------|--------|
| Learning Rate | 1e-3 | [5e-4, 1e-3, 2e-3] | High |
| Batch Size | 16 | [8, 16, 32] | Medium |
| DKS Kernel Sizes | [7,15,31,63] | [3,7,15], [7,15,31,63], [15,31,63,127] | Medium |
| Num Bands (MSPA) | 4 | [2, 4, 8] | Low-Medium |
| TFCL Temperature | 0.1 | [0.05, 0.1, 0.2] | Low |

**Note**: Grid search is expensive. Consider after ablation studies confirm architectural choices.

---

## Stage 3: Extended Baselines & Cross-Dataset Validation

### 3.1 Additional Baseline Models (for SCI paper)

**Purpose**: Comprehensive SOTA comparison.

#### Models to Add
| Model | Description | Command Flag |
|-------|-------------|--------------|
| **TCN** | Temporal Convolutional Network | `--model tcn` |
| **Transformer** | Standard Transformer encoder | `--model transformer` |
| **InceptionTime** | Ensemble of Inception modules | `--model inceptiontime` |
| **ROCKET** | Random Convolutional Kernel Transform | `--model rocket` |
| **TinyHAR** | Lightweight mobile model | `--model tinyhar` |
| **DeepLSTM** | Deeper LSTM variant | `--model deeplstm` |

#### Commands
```bash
# TCN
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model tcn \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss \
  --out-dir ./outputs/baseline_tcn

# Transformer
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model transformer \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss \
  --out-dir ./outputs/baseline_transformer

# InceptionTime
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model inceptiontime \
  --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 16 --amp --weighted-loss \
  --out-dir ./outputs/baseline_inceptiontime
```

**Estimated Runtime**: 6 models × 3 hours (avg) = ~18 hours

---

### 3.2 Cross-Dataset Validation

**Purpose**: Evaluate generalization capability (critical for SCI Q4).

#### Datasets
1. **SisFall** (training) → **UniMiB-SHAR** (testing)
2. **SisFall** (training) → **KFall** (testing)
3. **SisFall + UniMiB** (training) → **KFall** (testing)

**Status**: Requires dataset preprocessing scripts (not yet implemented)

---

## Stage 4: Robustness Testing

### 4.1 Noise Robustness

**Purpose**: Evaluate model robustness to sensor noise.

```bash
# Gaussian Noise @ SNR 30dB, 20dB, 10dB
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 --run-robustness \
  --out-dir ./outputs/robustness_noise
```

### 4.2 Sensor Failure Simulation

**Purpose**: Test resilience to missing/corrupted sensor axes.

**Status**: Requires custom augmentation implementation

---

## Execution Strategy

### Immediate Next Steps (After Stage 1 Completes)

1. **Verify Stage 1 Results** (~1 hour)
   - Aggregate LOSO results for ResNet, LSTM, AMSNetV2
   - Check Val_F1 consistency across folds
   - Identify any failed folds or anomalies

2. **Launch Core Ablation Studies** (Priority 1)
   - Start with 3 variants in parallel: No DKS, No FAA, No MSPA
   - Monitor first fold results to catch issues early

3. **Extended Baselines** (Priority)
   - Launch TCN, Transformer, InceptionTime in parallel with ablations

### Resource Management

**Parallel Execution Limits**:
- Maximum 3 models in parallel (based on GPU memory/compute)
- Prioritize: Ablations > Baselines > Attention > Hyperparameter

**Checkpointing**:
- All experiments save to separate `--out-dir` directories
- Resume capability via `--resume` if needed

---

## Success Criteria for SCI Paper

### Minimum Requirements (SCI Q4)
- [x] Full LOSO validation (12 folds) ✓
- [ ] Multi-seed statistical validation (n≥3 seeds, 95% CI)
- [ ] Complete ablation study (all 7 variants)
- [ ] SOTA baseline comparison (≥5 models)
- [ ] Significance testing (paired t-test, p<0.05)

### Target Performance Metrics
- **AMSNetV2 (Full)**: Macro F1 ≥ 92%, Accuracy ≥ 93%
- **ResNet (Baseline)**: Macro F1 ≥ 90%, Accuracy ≥ 91%
- **LSTM (Baseline)**: Macro F1 ≥ 88%, Accuracy ≥ 89%

### Ablation Impact Expectations
- DKS removal: -2~4% F1 (largest impact expected)
- FAA removal: -1~3% F1
- MSPA removal: -1~2% F1
- TFCL removal: -0.5~2% F1
- Single-stream (time/freq only): -3~6% F1

---

## Timeline Estimate

| Stage | Tasks | Parallel Runs | Est. Time | Dependencies |
|-------|-------|---------------|-----------|--------------|
| **Stage 1** (Current) | ResNet, LSTM, AMSNetV2 | 3 | 6-8 hours | None |
| **Stage 2.1** | Core Ablations (7 variants) | 3 at a time | 14 hours | Stage 1 complete |
| **Stage 2.2** | Freq Methods (2 variants) | 2 | 12 hours | Stage 1 complete |
| **Stage 3.1** | Extended Baselines (6 models) | 3 at a time | 12 hours | Stage 1 complete |
| **Analysis** | Result aggregation, tables, figures | 1 | 4 hours | All experiments complete |
| **Total** | - | - | **48-56 hours** | - |

**Note**: Timeline assumes no failures, restarts, or debugging. Add 20% buffer for safety.

---

## Monitoring & Quality Control

### Real-time Monitoring
```bash
# Check all running experiments
tail -f outputs/stage1_*/experiment.log

# Monitor specific model progress
watch -n 60 "tail -n 5 outputs/ablation_*/experiment.log"

# Check background processes
ps aux | grep python
```

### Red Flags to Watch
- Val_F1 = 0.0000 (metrics calculation failure)
- NaN loss or metrics (gradient explosion, numerical instability)
- Extremely fast convergence (<5 epochs) suggesting memorization
- Val_F1 < 0.7 for AMSNetV2 (indicates architectural issue)

### Success Indicators
- Gradual Val_F1 improvement over epochs
- Consistent performance across seeds (std < 2%)
- Manual metrics match expected ranges

---

## Post-Experiment Analysis Tasks

### 1. Result Aggregation
- Collect `summary_results.json` from all experiment directories
- Compute mean ± std across seeds with 95% CI (t-distribution)
- Generate comparison tables (Accuracy, Precision, Recall, F1, Sensitivity, Specificity)

### 2. Statistical Testing
- Paired t-test for ablation comparisons (each ablation vs baseline)
- Bonferroni correction for multiple comparisons (α' = 0.05 / n_comparisons)
- Report effect size (Cohen's d) for significant differences

### 3. Visualization
- **Table 1**: LOSO results (baseline models comparison)
- **Table 2**: Ablation study results
- **Table 3**: Frequency method comparison
- **Figure 1**: Architecture diagram (AMSNetV2)
- **Figure 2**: Ablation bar chart (F1 scores)
- **Figure 3**: Confusion matrices (best models)
- **Figure 4**: Training curves (loss, Val_F1 over epochs)

### 4. Error Analysis
- Review `errors_seed*_loso_*.csv` files
- Identify common misclassification patterns
- Analyze per-subject performance variability

---

## Notes

- **Manual F1 Calculation**: Confirmed working in Stage 1 ✓
- **AMP Stability**: No issues detected with mixed precision training ✓
- **LOSO Scalability**: 12 folds feasible, expect ~2-6 hours per model ✓
- **Next Review**: After Stage 1 completes (~6-8 hours from now)

**Last Updated**: 2025-12-07 21:43 CST
