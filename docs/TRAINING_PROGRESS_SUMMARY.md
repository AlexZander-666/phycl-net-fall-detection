# 模型训练进展总结

## 当前背景
- 数据集与评估：SisFall，LOSO 12 折，种子 42 与 123，50 轮；混合精度与加权损失已启用（参见各 `outputs/*_final/experiment_config.yaml`）。
- 统计口径：下表指标取自 `summary_results.json`，为两种子跨折的均值。

## 已完成模型结果
| 模型 | Accuracy | Macro F1 | Sensitivity | Specificity | 结果目录 |
| --- | --- | --- | --- | --- | --- |
| AMSNetV2 | 98.04% | 97.98% | 97.67% | 98.30% | `outputs/stage1_amsv2_final/summary_results.json` |
| InceptionTime | 97.91% | 97.85% | 97.82% | 97.97% | `outputs/stage1_inceptiontime_final/summary_results.json` |
| TCN | 97.13% | 97.04% | 96.43% | 97.63% | `outputs/stage1_tcn_final/summary_results.json` |
| Transformer | 95.48% | 95.34% | 94.71% | 96.02% | `outputs/stage1_transformer_final/summary_results.json` |
| ResNet | 95.13% | 94.98% | 94.41% | 95.64% | `outputs/stage1_resnet_final/summary_results.json` |
| LSTM | 95.02% | 94.86% | 94.35% | 95.50% | `outputs/stage1_lstm_final/summary_results.json` |

备注：
- 以上模型均为“最终配置”版本，批大小分别为 AMSNetV2=256、LSTM=192、ResNet=128（见 `FINAL_TRAINING_CONFIG_REPORT.md`）。
- 所有模型保持检测率 100%（未漏检），推理延迟统计为 0ms（离线评估）。

## 正在训练/未完成的任务
- Ablation - No TFCL：`outputs/ablation_no_tfcl/experiment.log` 显示 Seed 42 在 fold SA10 已到第 20 轮，Val_F1 最优 0.9947，`summary_results.json` 尚未生成。
- Ablation - No DKS：`outputs/ablation_no_dks/experiment.log` 显示 Seed 42 在 fold SA06 第 21 轮，Val_F1 最优 0.9621，`summary_results.json` 为空。
- Ablation - No FAA：`outputs/ablation_no_faa/experiment.log` 显示 Seed 42 在 fold SA05 第 10 轮，Val_F1 最优 0.9781，尚未汇总结果。

## 监控与后续建议
- 监控日志：`tail -f outputs/ablation_no_tfcl/experiment.log` 等查看实时 Val_F1。
- 结果汇总：各 ablation 完成全部折与种子后运行 `analyze_results.py --dir <out_dir>` 或直接检查生成的 `summary_results.json`。
- 若需追加基线对比，可参考已完成模型的配置与指标（见上表），确保评价口径一致。
