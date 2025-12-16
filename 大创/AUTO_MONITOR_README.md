# 自动训练监控脚本使用说明

**Date**: 2025-12-07 23:35 CST
**Purpose**: 当前训练（ResNet/LSTM/AMSNetV2/TCN）完成后自动启动 Transformer 和 InceptionTime 训练

---

## 快速启动 (Quick Start)

### 方法 1: 双击批处理文件（推荐）

直接双击 `start_auto_monitor.bat` 即可启动监控脚本。

### 方法 2: 命令行启动

```bash
# Windows PowerShell 或 CMD
python auto_train_next.py
```

---

## 脚本功能说明

### 监控逻辑

脚本每 60 秒检查一次以下模型的训练日志：

1. **ResNet**: `outputs/stage1_resnet_final/experiment.log`
2. **LSTM**: `outputs/stage1_lstm_final/experiment.log`
3. **AMSNetV2**: `outputs/stage1_amsv2_final/experiment.log`
4. **TCN**: `outputs/stage1_tcn_final/experiment.log`

### 完成检测方式

脚本通过以下方式判断训练是否完成：

1. **关键字检测**: 日志中出现 "All experiments completed", "Summary results saved", "LOSO validation complete"
2. **Checkpoint 计数**: 检测到 24 次 "Best model saved" (12 folds × 2 seeds)
3. **Summary 文件**: 检测到 `summary_results.json` 文件生成

### 自动启动的新模型

#### Transformer

```bash
python DMC_Net_experiments.py \
  --dataset sisfall --data-root ./data --model transformer \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 128 --lr 0.003 --num-workers 4 \
  --amp --weighted-loss \
  --out-dir ./outputs/stage1_transformer_final
```

**配置参数**:
- Batch Size: 128 (与 AMSNetV2 相同)
- Learning Rate: 0.003 (sqrt scaling)
- 预计 GPU 内存: ~4-5GB
- 预计训练时间: ~4-5 hours

#### InceptionTime

```bash
python DMC_Net_experiments.py \
  --dataset sisfall --data-root ./data --model inceptiontime \
  --eval-mode loso --seeds 42 123 --epochs 50 \
  --batch-size 96 --lr 0.0025 --num-workers 4 \
  --amp --weighted-loss \
  --out-dir ./outputs/stage1_inceptiontime_final
```

**配置参数**:
- Batch Size: 96 (与 LSTM 相同)
- Learning Rate: 0.0025
- 预计 GPU 内存: ~3-4GB
- 预计训练时间: ~4-5 hours

---

## 启动条件

### GPU 内存检查

脚本会在启动新模型前检查 GPU 内存：
- **最小空闲内存**: 4GB (4000 MiB)
- **当前 GPU 状态**: 10.9GB 使用中，5.0GB 空闲
- **安全性**: ✅ 满足条件，可以启动

### 启动顺序

1. 当任意一个当前模型完成时，首先启动 **Transformer**
2. 等待 30 秒后启动 **InceptionTime**
3. 如果 GPU 内存不足，等待 5 分钟后重试

---

## 日志文件

### 监控脚本日志

- **文件路径**: `auto_train_monitor.log`
- **内容**: 监控脚本的运行状态、检测结果、启动记录

**示例日志**:
```
2025-12-07 23:35:00 - INFO - 自动训练监控脚本已启动 (Auto Training Monitor Started)
2025-12-07 23:36:00 - INFO - [2025-12-07 23:36:00] ⏳ No models completed yet. Checking again in 60s...
2025-12-07 23:45:00 - INFO - [2025-12-07 23:45:00] ✅ Detected completed models: ['ResNet']
2025-12-07 23:45:00 - INFO - GPU Memory: 6543 MiB used, 9833 MiB free
2025-12-07 23:45:00 - INFO - 🚀 Starting Transformer training...
2025-12-07 23:45:05 - INFO - ✅ Transformer launched successfully
2025-12-07 23:45:35 - INFO - 🚀 Starting InceptionTime training...
2025-12-07 23:45:40 - INFO - ✅ InceptionTime launched successfully
2025-12-07 23:45:40 - INFO - 🎉 All new models (Transformer & InceptionTime) have been launched!
```

### 新模型训练日志

- **Transformer**: `outputs/transformer_final.log`
- **InceptionTime**: `outputs/inceptiontime_final.log`

---

## 预期时间线

### 当前训练预计完成时间

根据当前进度估算：

| Model | Current Progress | Est. Completion |
|-------|------------------|-----------------|
| ResNet | SA04 Ep13/50 | ~3-4 hours (最快) |
| LSTM | SA04 Ep2/50 | ~5-6 hours |
| AMSNetV2 | SA02 Ep6/50 | ~5-6 hours |
| TCN | SA04 Ep11/50 | ~4-5 hours |

**首个完成**: ResNet，预计 2025-12-08 02:35 - 03:35 CST

### 新模型启动后时间线

假设 ResNet 于 03:00 完成：

- **03:00**: 监控脚本检测到 ResNet 完成
- **03:00**: 自动启动 Transformer 训练
- **03:00:30**: 自动启动 InceptionTime 训练
- **07:00 - 08:00**: Transformer & InceptionTime 完成（预计 4-5 小时）

**总时间线**:
- **当前 → 03:00**: 当前 4 个模型训练
- **03:00 → 08:00**: Transformer & InceptionTime 训练
- **08:00**: 所有 6 个模型训练完成

---

## 停止监控脚本

### 方法 1: Ctrl+C

在监控脚本运行的终端按 `Ctrl+C` 可以安全退出。

### 方法 2: 关闭终端窗口

直接关闭终端窗口也会停止监控脚本（但不会停止已启动的训练任务）。

---

## 故障排查

### 问题 1: 脚本无法检测到模型完成

**原因**: 日志文件路径不正确或完成标志未出现

**解决方案**:
1. 检查日志文件是否存在: `dir outputs\stage1_*_final\experiment.log`
2. 手动检查日志文件末尾是否有 "Summary results saved" 等标志
3. 如有必要，修改 `auto_train_next.py` 中的 `COMPLETION_MARKERS` 列表

### 问题 2: GPU 内存不足，新模型无法启动

**原因**: 当前训练模型尚未完全释放 GPU 内存

**解决方案**:
- 脚本会自动等待 5 分钟后重试
- 如果长时间无法启动，手动检查 GPU 状态: `nvidia-smi`
- 如有必要，停止一个当前训练任务以释放内存

### 问题 3: 新模型启动失败

**原因**: 命令行参数错误或 Python 环境问题

**解决方案**:
1. 检查 `auto_train_monitor.log` 中的错误信息
2. 手动测试启动命令:
   ```bash
   python DMC_Net_experiments.py --dataset sisfall --model transformer --eval-mode loso --seeds 42 --epochs 1
   ```
3. 确保 Python 环境中已安装所有依赖库

---

## 手动启动替代方案

如果监控脚本出现问题，可以手动启动新模型：

### Transformer

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model transformer --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 128 --lr 0.003 --num-workers 4 --amp --weighted-loss --out-dir ./outputs/stage1_transformer_final 2>&1 | tee outputs/transformer_final.log &
```

### InceptionTime

```bash
python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model inceptiontime --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 96 --lr 0.0025 --num-workers 4 --amp --weighted-loss --out-dir ./outputs/stage1_inceptiontime_final 2>&1 | tee outputs/inceptiontime_final.log &
```

---

## 输出文件

### 训练完成后生成的文件

**Transformer**:
- `outputs/stage1_transformer_final/experiment.log` - 训练日志
- `outputs/stage1_transformer_final/summary_results.json` - 汇总结果
- `outputs/stage1_transformer_final/ckpt_best_seed42.pth` - 最佳模型（Seed 42）
- `outputs/stage1_transformer_final/ckpt_best_seed123.pth` - 最佳模型（Seed 123）

**InceptionTime**:
- `outputs/stage1_inceptiontime_final/experiment.log` - 训练日志
- `outputs/stage1_inceptiontime_final/summary_results.json` - 汇总结果
- `outputs/stage1_inceptiontime_final/ckpt_best_seed42.pth` - 最佳模型（Seed 42）
- `outputs/stage1_inceptiontime_final/ckpt_best_seed123.pth` - 最佳模型（Seed 123）

---

## 注意事项

1. **不要关闭当前训练的终端窗口**: 监控脚本会在新的终端窗口启动新模型
2. **保持监控脚本运行**: 如果提前关闭监控脚本，新模型不会自动启动
3. **GPU 内存监控**: 脚本会自动检查 GPU 内存，确保不会 OOM
4. **日志文件备份**: 所有日志都保存在 `outputs/` 目录，训练完成后请及时备份

---

## 技术细节

### Learning Rate Scaling

使用 **Square Root Scaling Rule** (Hoffer et al. 2017):

```python
# Transformer (batch=128 vs baseline 16)
batch_ratio = 128 / 16 = 8
lr_new = 0.001 × sqrt(8) ≈ 0.003

# InceptionTime (batch=96 vs baseline 16)
batch_ratio = 96 / 16 = 6
lr_new = 0.001 × sqrt(6) ≈ 0.0025
```

### 完成检测算法

```python
def check_training_complete(log_path):
    # 方法1: 关键字匹配
    if 'All experiments completed' in log_content:
        return True

    # 方法2: Checkpoint 计数
    if log_content.count('Best model saved') >= 24:  # 12 folds × 2 seeds
        return True

    # 方法3: Summary 文件检查
    if os.path.exists(f'{log_dir}/summary_results.json'):
        return True

    return False
```

---

**创建时间**: 2025-12-07 23:35 CST
**脚本版本**: 1.0
**作者**: Claude Code
**目的**: 自动化 Stage 1 baseline 模型训练流程
