# 消融实验队列管理脚本 - 配置说明

**Date**: 2025-12-08 00:00 CST
**Purpose**: 智能管理 Baseline 训练和 Ablation 实验，最大化 GPU 利用率

---

## 核心逻辑

### 启动策略

```
当 2 个 baseline 完成 → 启动第 1 个 ablation
之后每完成 1 个 baseline → 启动 1 个 ablation
总共启动 6 个 ablation 实验
```

### 时间线示例

假设 baseline 完成顺序：ResNet → TCN → Transformer → LSTM → InceptionTime → AMSNetV2

```
03:00 - ResNet 完成 (第 1 个)
04:00 - TCN 完成 (第 2 个) → ✅ 启动 No_DKS (优先级 1)
05:00 - Transformer 完成 (第 3 个) → ✅ 启动 No_FAA (优先级 2)
06:00 - LSTM 完成 (第 4 个) → ✅ 启动 No_MSPA (优先级 3)
07:00 - InceptionTime 完成 (第 5 个) → ✅ 启动 No_TFCL (优先级 4)
08:00 - AMSNetV2 完成 (第 6 个) → ✅ 启动 Time_Only (优先级 5)
08:30 - (所有 baseline 完成) → ✅ 启动 Freq_Only (优先级 6)
```

---

## 消融实验配置

### 超参数配置（所有消融实验统一）

**重要**: 为了公平比较，所有消融实验使用与完整 AMSNetV2 相同的超参数：

```yaml
模型: AMSNetV2 (with ablations)
批次大小: 256          # 与 baseline AMSNetV2 相同
学习率: 0.004          # sqrt(256/16) × 0.001 = 4 × 0.001
优化器: AdamW
权重衰减: 1e-4
Warmup Epochs: 10
总 Epochs: 50
随机种子: [42, 123, 456]  # 3 个种子，用于统计显著性检验
AMP: Enabled
Weighted Loss: Enabled
Num Workers: 8
```

### 为什么使用这些超参数？

1. **Batch Size = 256**:
   - 与 Stage 1 的 AMSNetV2 一致
   - 充分利用 GPU 内存（~5-6GB）
   - 稳定的梯度估计

2. **Learning Rate = 0.004**:
   - 使用 sqrt scaling rule: `lr = 0.001 × sqrt(256/16) = 0.004`
   - 匹配 batch size 的增加

3. **3 Seeds (42, 123, 456)**:
   - 用于统计显著性检验（paired t-test）
   - 计算 95% 置信区间
   - 符合 SCI 论文要求

4. **Num Workers = 8**:
   - 多线程数据加载
   - 避免 GPU 等待数据

---

## 消融实验列表（按优先级）

### 1. No_DKS (优先级 1) 🔥 最重要

**描述**: 禁用动态卷积核选择 (Dynamic Kernel Selection)

**命令参数**:
```bash
--ablation dks:False
--use-tfcl  # 保留 TFCL
```

**预期影响**: -2~4% F1 (最大影响)

**原因**: DKS 是核心创新，通过物理先验（SVM, Jerk, 冲击持续时间）动态选择卷积核大小

---

### 2. No_FAA (优先级 2)

**描述**: 禁用 Fall-Aware Attention

**命令参数**:
```bash
--ablation faa:False
--use-tfcl  # 保留 TFCL
```

**预期影响**: -1~3% F1

**原因**: FAA 通过多物理线索注意力（SVM 幅度, Jerk, Jerk Rate）强化跌倒特征

---

### 3. No_MSPA (优先级 3)

**描述**: 禁用多尺度频谱金字塔 (Multi-Scale Spectral Pyramid Attention)

**命令参数**:
```bash
--ablation mspa:False
--use-tfcl  # 保留 TFCL
```

**预期影响**: -1~2% F1

**原因**: MSPA 通过自适应频段分析（0-2Hz, 2-8Hz, 8-20Hz, >20Hz）提取频域特征

---

### 4. No_TFCL (优先级 4)

**描述**: 禁用时频对比学习 (Time-Frequency Contrastive Learning)

**命令参数**:
```bash
# 不加 --use-tfcl
```

**预期影响**: -0.5~2% F1

**原因**: TFCL 通过层级对齐（时域↔频域）提高特征表征质量

---

### 5. Time_Only (优先级 5)

**描述**: 仅保留时域分支 (移除频域分支)

**命令参数**:
```bash
--ablation freq_only  # 注意: freq_only 表示移除频域，保留时域
--use-tfcl
```

**预期影响**: -3~5% F1

**原因**: 证明双流架构的必要性，频域信息对跌倒检测很重要

---

### 6. Freq_Only (优先级 6)

**描述**: 仅保留频域分支 (移除时域分支)

**命令参数**:
```bash
--ablation time_only  # 注意: time_only 表示移除时域，保留频域
--use-tfcl
```

**预期影响**: -4~6% F1

**原因**: 时域分支比频域更重要，证明时域是主要信息源

---

## GPU 内存管理

### 内存需求估算

| 实验 | 预计内存 | 最小空闲内存 |
|------|---------|-------------|
| No_DKS | ~5-6 GB | 6000 MiB |
| No_FAA | ~5-6 GB | 6000 MiB |
| No_MSPA | ~5-6 GB | 6000 MiB |
| No_TFCL | ~4-5 GB | 6000 MiB (TFCL 节省内存) |
| Time_Only | ~3-4 GB | 6000 MiB (单流更轻量) |
| Freq_Only | ~3-4 GB | 6000 MiB |

### 安全启动策略

脚本会在启动每个 ablation 前检查：
1. **GPU 空闲内存 >= 6000 MiB (6GB)**
2. 如果不足，等待 5 分钟后重试
3. 确保不会 OOM (Out of Memory)

---

## 启动方法

### 方法 1: 批处理文件启动（推荐）

```bash
# 双击运行
start_ablation_queue.bat
```

### 方法 2: Python 直接启动

```bash
python ablation_queue_manager.py
```

### 方法 3: 后台启动

```bash
# PowerShell
Start-Process python -ArgumentList "ablation_queue_manager.py" -WindowStyle Hidden
```

---

## 日志文件

### 队列管理器日志
- **文件**: `ablation_queue_manager.log`
- **内容**: 监控状态、启动记录、GPU 内存检查

### 各消融实验日志

| 实验 | 日志文件 | 输出目录 |
|------|---------|---------|
| No_DKS | `outputs/ablation_no_dks.log` | `outputs/ablation_no_dks/` |
| No_FAA | `outputs/ablation_no_faa.log` | `outputs/ablation_no_faa/` |
| No_MSPA | `outputs/ablation_no_mspa.log` | `outputs/ablation_no_mspa/` |
| No_TFCL | `outputs/ablation_no_tfcl.log` | `outputs/ablation_no_tfcl/` |
| Time_Only | `outputs/ablation_time_only.log` | `outputs/ablation_time_only/` |
| Freq_Only | `outputs/ablation_freq_only.log` | `outputs/ablation_freq_only/` |

---

## 预期完成时间

### 单个消融实验时间

```
12 LOSO folds × 3 seeds × 50 epochs × ~180s/epoch ≈ 6 hours
```

### 总时间估算（并行执行）

假设 baseline 在 8:00 全部完成，6 个 ablation 陆续启动：

```
08:00 - No_DKS 启动
14:00 - No_DKS 完成，No_FAA 启动
20:00 - No_FAA 完成，No_MSPA 启动
02:00 (次日) - No_MSPA 完成，No_TFCL 启动
08:00 (次日) - No_TFCL 完成，Time_Only 启动
14:00 (次日) - Time_Only 完成，Freq_Only 启动
20:00 (次日) - Freq_Only 完成

总时间: ~36 hours (1.5 天)
```

**如果并行运行 2-3 个 ablation**: 可缩短至 **12-18 hours**

---

## 实时监控命令

### 查看队列管理器状态

```bash
# 查看最新 10 行日志
powershell -Command "Get-Content ablation_queue_manager.log | Select-Object -Last 10"

# 实时跟踪日志
powershell -Command "Get-Content ablation_queue_manager.log -Wait"
```

### 查看当前运行的消融实验

```bash
# 查看所有 Python 进程
tasklist | findstr python

# 查看 GPU 状态
nvidia-smi
```

### 查看特定消融实验进度

```bash
# 查看 No_DKS 最新 Val_F1
powershell -Command "Get-Content outputs\ablation_no_dks\experiment.log | Select-String 'Val_F1' | Select-Object -Last 5"

# 查看 No_FAA 最新进度
powershell -Command "Get-Content outputs\ablation_no_faa.log | Select-Object -Last 20"
```

---

## 故障排查

### 问题 1: 消融实验未自动启动

**可能原因**:
- Baseline 未被识别为完成
- GPU 内存不足

**解决方案**:
1. 检查 baseline 日志是否包含 "Summary results saved"
2. 手动检查 GPU 内存: `nvidia-smi`
3. 查看队列管理器日志: `type ablation_queue_manager.log`

### 问题 2: GPU OOM (内存溢出)

**可能原因**:
- 多个实验同时运行占用过多内存

**解决方案**:
1. 停止一些训练任务
2. 减小 batch size (256 → 192 → 128)
3. 修改脚本中的 `min_gpu_free` 参数（增加到 8000）

### 问题 3: 消融实验训练失败

**可能原因**:
- 参数错误或代码 bug

**解决方案**:
1. 查看实验日志文件（如 `outputs/ablation_no_dks.log`）
2. 手动测试命令:
   ```bash
   python DMC_Net_experiments.py --dataset sisfall --model amsv2 --ablation dks:False --epochs 1
   ```

---

## 手动启动替代方案

如果自动队列管理出现问题，可以手动逐个启动：

### No_DKS

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --use-tfcl --ablation dks:False --out-dir ./outputs/ablation_no_dks 2>&1 | tee outputs/ablation_no_dks.log &
```

### No_FAA

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --use-tfcl --ablation faa:False --out-dir ./outputs/ablation_no_faa 2>&1 | tee outputs/ablation_no_faa.log &
```

### No_MSPA

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --use-tfcl --ablation mspa:False --out-dir ./outputs/ablation_no_mspa 2>&1 | tee outputs/ablation_no_mspa.log &
```

### No_TFCL

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --out-dir ./outputs/ablation_no_tfcl 2>&1 | tee outputs/ablation_no_tfcl.log &
```

### Time_Only

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --use-tfcl --ablation freq_only --out-dir ./outputs/ablation_time_only 2>&1 | tee outputs/ablation_time_only.log &
```

### Freq_Only

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 --epochs 50 --batch-size 256 --lr 0.004 --num-workers 8 --amp --weighted-loss --use-tfcl --ablation time_only --out-dir ./outputs/ablation_freq_only 2>&1 | tee outputs/ablation_freq_only.log &
```

---

## 重要注意事项

### 1. 超参数一致性 ⚠️

**关键**: 所有消融实验必须使用相同的超参数（batch=256, lr=0.004, seeds=[42,123,456]），否则比较不公平。

### 2. Ablation 参数理解 ⚠️

- `--ablation freq_only`: 移除**频域**分支 → 仅保留时域 (Time-Only)
- `--ablation time_only`: 移除**时域**分支 → 仅保留频域 (Freq-Only)

**看起来反直觉，但这是代码实现方式！**

### 3. TFCL 启动标志 ⚠️

- 大部分实验: `--use-tfcl` (启用对比学习)
- No_TFCL 实验: **不加** `--use-tfcl` (禁用对比学习)

### 4. GPU 内存监控 ⚠️

如果同时运行多个实验导致 OOM，脚本会自动等待，但建议手动监控 GPU 状态。

---

## 完成后的工作

### 1. 收集所有结果

```bash
# 查看所有 summary_results.json
dir outputs\ablation_*\summary_results.json
```

### 2. 创建对比表格

参考 STAGE_2_TRAINING_PLAN.md 中的 Table 2 模板。

### 3. 统计显著性检验

使用 Python scipy.stats 进行 paired t-test。

---

**创建时间**: 2025-12-08 00:00 CST
**脚本版本**: 1.0
**目的**: 智能管理消融实验队列，最大化 GPU 利用率
