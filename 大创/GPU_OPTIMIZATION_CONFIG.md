# GPU Optimization Configuration Guide

**Date**: 2025-12-07
**GPU**: NVIDIA RTX 4090 Laptop (16GB VRAM)
**Current Status**: Severe GPU underutilization (2.3GB/16GB used, 14% utilization)

---

## Current Configuration (Baseline)

```yaml
# From outputs/stage1_resnet/experiment.log:1
Hyperparameters:
  batch_size: 16              # ❌ Too small for RTX 4090
  lr: 0.001
  accum_steps: 1              # ❌ No gradient accumulation
  warmup_epochs: 5
  epochs: 50
  seeds: [42, 123]
  num_workers: 0              # ❌ Single-threaded data loading
  amp: True                   # ✓ Mixed precision enabled
  weighted_loss: True         # ✓ Class balancing enabled

Model Sizes:
  ResNet: 0.01M params (10K)
  LSTM: ~0.5M params
  AMSNetV2: 1.65M params

GPU Stats (from nvidia-smi):
  Memory Used: 2336 MiB / 16376 MiB (14%)
  Memory Free: 13715 MiB (83%)
  GPU Utilization: 64%
  Memory Utilization: 2%
```

---

## Optimization Strategies

### Strategy A: Aggressive (Recommended for Stage 2)

**Target**: Maximize throughput and GPU utilization

```bash
# For AMSNetV2 (largest model)
python DMC_Net_experiments.py \
  --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 \
  --epochs 50 \
  --batch-size 128 \              # 8x increase (16→128)
  --accum-steps 2 \                # Effective batch = 256
  --lr 0.003 \                     # LR scaled by sqrt(batch_ratio) = sqrt(8) ≈ 2.8
  --warmup-epochs 10 \             # Longer warmup for large batch
  --num-workers 4 \                # Multi-threaded data loading
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/amsv2_optimized

# For LSTM
--batch-size 96 --lr 0.0025 --num-workers 4

# For ResNet
--batch-size 64 --lr 0.002 --num-workers 2
```

**Expected Improvements**:
- Memory usage: 2.3GB → **8-10GB** (3-4x increase)
- Training speed: +40~60% faster
- GPU utilization: 64% → **85-95%**
- Convergence: More stable (reduced gradient noise)

**Risks**:
- May need to tune LR if convergence unstable
- Requires more warmup epochs

---

### Strategy B: Conservative (Safe Upgrade)

**Target**: Moderate improvement without risk

```bash
python DMC_Net_experiments.py \
  --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 \
  --epochs 50 \
  --batch-size 64 \                # 4x increase (16→64)
  --lr 0.002 \                     # LR scaled by sqrt(4) = 2
  --num-workers 2 \
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/amsv2_conservative
```

**Expected Improvements**:
- Memory usage: 2.3GB → **5-6GB** (2x increase)
- Training speed: +20~30% faster
- GPU utilization: 64% → **75-85%**

---

### Strategy C: Extreme (Maximum Utilization)

**Target**: Push RTX 4090 to limits

```bash
python DMC_Net_experiments.py \
  --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 456 789 1024 \  # 5 seeds
  --epochs 100 \                   # More epochs for better convergence
  --batch-size 256 \               # 16x increase (16→256)
  --accum-steps 1 \
  --lr 0.004 \                     # LR scaled by sqrt(16) = 4
  --warmup-epochs 15 \             # Extended warmup
  --num-workers 8 \                # Max data loading threads
  --hidden-dim 128 \               # Increase model capacity (AMSNetV2 only)
  --n-blocks 6 \                   # More layers
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/amsv2_extreme
```

**Expected Improvements**:
- Memory usage: 2.3GB → **12-14GB** (5-6x, near full utilization)
- Training speed: +80~100% faster (nearly 2x)
- GPU utilization: 64% → **95-100%**
- Model capacity: 1.65M → **3-4M params**
- Potential F1 improvement: +0.5~1% (larger model)

**Risks**:
- May OOM if batch_size=256 too large (fallback to 192)
- Requires careful LR tuning
- Longer training time per epoch (but fewer epochs needed)

---

## Learning Rate Scaling Rules

**Linear Scaling Rule** (Goyal et al. 2017):
```
LR_new = LR_base × (batch_new / batch_base)
```

**Square Root Scaling Rule** (Hoffer et al. 2017, **recommended**):
```
LR_new = LR_base × sqrt(batch_new / batch_base)
```

**Example**:
```python
# Baseline
batch_base = 16, LR_base = 0.001

# Strategy A (batch=128)
batch_ratio = 128/16 = 8
LR_new = 0.001 × sqrt(8) ≈ 0.001 × 2.83 ≈ 0.003

# Strategy C (batch=256)
batch_ratio = 256/16 = 16
LR_new = 0.001 × sqrt(16) = 0.001 × 4 = 0.004
```

---

## Num Workers Tuning

**Rule of thumb**: `num_workers = min(CPU_cores / num_parallel_jobs, 8)`

**Your setup**:
- CPU cores: Unknown (check with `psutil.cpu_count()`)
- Parallel jobs: 3 models running simultaneously
- Recommended: `num_workers = 2~4` per job

**Guidelines**:
- `num_workers=0`: Single-threaded, may bottleneck GPU
- `num_workers=2`: Good for 4-8 core CPUs
- `num_workers=4`: Good for 8-16 core CPUs
- `num_workers>8`: Diminishing returns, may cause overhead

---

## Gradient Accumulation

**When to use**:
- Simulate large batch sizes when OOM
- Maintain gradient statistics of large batches

**Formula**:
```
Effective Batch Size = batch_size × accum_steps × num_gpus
```

**Example** (Strategy A):
```python
batch_size = 128
accum_steps = 2
num_gpus = 1
Effective Batch = 128 × 2 × 1 = 256
```

**Trade-off**:
- ✓ Larger effective batch → more stable gradients
- ✗ Slower updates → more iterations per epoch

---

## Stage 2 Ablation Study Configs

### Core Ablations (Priority 1)

All ablations use **Strategy A** (batch=128, lr=0.003):

```bash
# Baseline (Full Model)
python DMC_Net_experiments.py --dataset sisfall --model amsv2 \
  --eval-mode loso --seeds 42 123 456 --epochs 50 \
  --batch-size 128 --lr 0.003 --num-workers 4 \
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/ablation_baseline

# No DKS
--ablation dks:False --out-dir ./outputs/ablation_no_dks

# No FAA
--ablation faa:False --out-dir ./outputs/ablation_no_faa

# No MSPA
--ablation mspa:False --out-dir ./outputs/ablation_no_mspa

# No TFCL
# Remove --use-tfcl flag
--out-dir ./outputs/ablation_no_tfcl

# Time-Only (No Frequency Branch)
--ablation time_only --out-dir ./outputs/ablation_time_only

# Freq-Only (No Time Branch)
--ablation freq_only --out-dir ./outputs/ablation_freq_only
```

### Baseline Models (Priority 2)

```bash
# ResNet (use conservative config due to small model)
python DMC_Net_experiments.py --dataset sisfall --model resnet \
  --eval-mode loso --seeds 42 123 456 --epochs 50 \
  --batch-size 64 --lr 0.002 --num-workers 2 \
  --amp --weighted-loss \
  --out-dir ./outputs/baseline_resnet_optimized

# LSTM
--model lstm --batch-size 96 --lr 0.0025 \
  --out-dir ./outputs/baseline_lstm_optimized

# TCN (new)
--model tcn --batch-size 128 --lr 0.003 \
  --out-dir ./outputs/baseline_tcn

# Transformer (new)
--model transformer --batch-size 128 --lr 0.003 \
  --out-dir ./outputs/baseline_transformer

# InceptionTime (new)
--model inceptiontime --batch-size 96 --lr 0.0025 \
  --out-dir ./outputs/baseline_inceptiontime
```

---

## Monitoring Commands

### Real-time GPU monitoring
```bash
# Watch GPU utilization every 2 seconds
watch -n 2 nvidia-smi

# Detailed stats
nvidia-smi dmon -s u -d 2  # GPU utilization only

# Memory usage over time
nvidia-smi --query-gpu=timestamp,memory.used,memory.free,utilization.gpu --format=csv -l 5
```

### Training progress
```bash
# Tail all logs
tail -f outputs/stage1_*/experiment.log

# Monitor specific model
tail -f outputs/stage1_amsv2/experiment.log | grep "Val_F1"

# Check epoch timing
grep "Ep [0-9]*:" outputs/stage1_amsv2/experiment.log | tail -n 20
```

### Process management
```bash
# Check running Python processes
ps aux | grep python

# Check CPU/memory usage
htop

# GPU process tree
nvidia-smi pmon -s u -d 2
```

---

## Expected Timeline (After Optimization)

**Current (Baseline, batch=16)**:
- ResNet: ~2 hours (12 folds × 2 seeds × 50 epochs)
- LSTM: ~3 hours
- AMSNetV2: ~6 hours
- **Total**: ~6-8 hours (parallel)

**After Strategy A (batch=128)**:
- ResNet: ~1.5 hours (↓25%)
- LSTM: ~2 hours (↓33%)
- AMSNetV2: ~3.5 hours (↓42%)
- **Total**: ~3.5-4.5 hours (parallel, ↓40%)

**After Strategy C (batch=256, extreme)**:
- AMSNetV2: ~2.5 hours (↓58%)
- **Total Stage 2 (7 ablations)**: ~17 hours (vs 42 hours baseline)

---

## Troubleshooting

### Issue 1: OOM (Out of Memory)

**Symptoms**: `RuntimeError: CUDA out of memory`

**Solutions**:
1. Reduce batch_size: 256→192→128→64
2. Enable gradient checkpointing (if implemented in model)
3. Reduce model size: `--hidden-dim 64` (from 128)
4. Disable AMP (fallback, not recommended)

### Issue 2: Training Unstable (Loss NaN or Diverges)

**Symptoms**: Loss becomes NaN after few epochs

**Solutions**:
1. Reduce LR: 0.004→0.003→0.002
2. Increase warmup: `--warmup-epochs 10` (from 5)
3. Enable gradient clipping (already in code at max_norm=1.0)
4. Reduce batch size

### Issue 3: Data Loading Bottleneck

**Symptoms**: GPU utilization <70%, CPU at 100%

**Solutions**:
1. Increase `num_workers`: 2→4→8
2. Enable pin_memory (already enabled in code)
3. Use SSD for data storage (not HDD)

### Issue 4: Slower Training Despite Higher Batch

**Cause**: Per-step time increases with batch size

**Expected behavior**:
- batch=16: ~0.1s/step, 100 steps/epoch → 10s/epoch
- batch=128: ~0.3s/step, 12 steps/epoch → 3.6s/epoch (↓64% total time)

**If not faster**: Check data loading (num_workers), CPU bottleneck

---

## Immediate Action Plan

### Option 1: Continue Current Training + Optimize Stage 2

**Keep current jobs running** (baseline configs, for comparison):
- Stage 1 will complete in ~6-8 hours with original configs
- Use optimized configs for **all Stage 2 experiments**

**Pros**:
- No wasted computation
- Baseline results for comparison
- Stage 2 benefits from optimization

**Commands**:
```bash
# After Stage 1 completes, launch optimized Stage 2
# Use Strategy A configs for all ablations (see above)
```

---

### Option 2: Stop & Restart with Optimized Configs (Aggressive)

**Stop all current training**:
```bash
# Kill all Python processes
pkill -f "python DMC_Net_experiments.py"

# Or kill specific processes
kill -9 <PID>  # Replace with actual PIDs
```

**Restart with optimized configs**:
```bash
# ResNet (Conservative)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model resnet \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 64 --lr 0.002 --num-workers 2 \
  --amp --weighted-loss \
  --out-dir ./outputs/stage1_resnet_optimized 2>&1 | tee outputs/resnet_optimized.log &

# LSTM (Moderate)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model lstm \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 96 --lr 0.0025 --num-workers 4 \
  --amp --weighted-loss \
  --out-dir ./outputs/stage1_lstm_optimized 2>&1 | tee outputs/lstm_optimized.log &

# AMSNetV2 (Aggressive)
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 128 --lr 0.003 --num-workers 4 \
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/stage1_amsv2_optimized 2>&1 | tee outputs/amsv2_optimized.log &
```

**Pros**:
- Faster Stage 1 completion (~3-4 hours instead of 6-8)
- Better GPU utilization from start

**Cons**:
- Lose current progress (ResNet SA01 fold completed)

---

### Option 3: Hybrid (Recommended)

**Let ResNet continue** (already finished SA01 fold, only ~1 hour left):
- ResNet is small (10K params), batch=16 is acceptable

**Stop & restart LSTM + AMSNetV2** with optimized configs:
```bash
# Find and kill LSTM + AMSNetV2 processes
ps aux | grep python | grep -E "(lstm|amsv2)"
kill -9 <LSTM_PID> <AMSV2_PID>

# Restart with optimized configs
# LSTM
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model lstm \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 96 --lr 0.0025 --num-workers 4 \
  --amp --weighted-loss \
  --out-dir ./outputs/stage1_lstm_optimized 2>&1 | tee outputs/lstm_optimized.log &

# AMSNetV2
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 128 --lr 0.003 --num-workers 4 \
  --amp --weighted-loss --use-tfcl \
  --out-dir ./outputs/stage1_amsv2_optimized 2>&1 | tee outputs/amsv2_optimized.log &
```

**Pros**:
- Best balance: preserve ResNet progress, optimize heavy models
- Significant speedup for LSTM (1 hour saved) and AMSNetV2 (2-3 hours saved)

**Cons**:
- ResNet baseline still uses batch=16 (but acceptable given model size)

---

## Recommendations

### For Stage 1 (Current)
**Use Option 3 (Hybrid)**:
- Keep ResNet running (minimal benefit from optimization)
- Restart LSTM + AMSNetV2 with optimized configs
- **Save 3-4 hours total**

### For Stage 2 (Ablations)
**Use Strategy A (Aggressive)** for all experiments:
- Batch=128, LR=0.003, num_workers=4
- **Save ~25 hours** (42h → 17h for 7 ablations)

### For Final SCI Experiments
**Use Strategy C (Extreme)**:
- Batch=256, LR=0.004, num_workers=8
- Increase epochs to 100 for better convergence
- Use 5 seeds (42, 123, 456, 789, 1024) for statistical rigor
- **Expected F1 improvement**: +0.5~1% (from larger model capacity)

---

## Summary Table

| Config | Batch | LR | Workers | Memory | Speed | Use Case |
|--------|-------|-------|---------|--------|-------|----------|
| **Baseline** | 16 | 0.001 | 0 | 2.3GB | 1.0x | ❌ Wasteful |
| **Conservative** | 64 | 0.002 | 2 | 5-6GB | 1.3x | Small models |
| **Aggressive** | 128 | 0.003 | 4 | 8-10GB | 1.6x | ✓ Stage 2 |
| **Extreme** | 256 | 0.004 | 8 | 12-14GB | 2.0x | ✓ Final SCI |

---

## References

**Learning Rate Scaling**:
- Goyal et al. (2017): "Accurate, Large Minibatch SGD: Training ImageNet in 1 Hour"
- Hoffer et al. (2017): "Train longer, generalize better: closing the generalization gap in large batch training of neural networks"

**Mixed Precision Training**:
- Micikevicius et al. (2018): "Mixed Precision Training" (NVIDIA)

**Data Loading Optimization**:
- PyTorch DataLoader Documentation: https://pytorch.org/docs/stable/data.html

---

**Last Updated**: 2025-12-07 21:50 CST
