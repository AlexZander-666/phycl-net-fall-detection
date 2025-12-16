# 投稿必备材料草稿（按 docs/1.md 要求梳理）

## 标题与摘要（待定）
- 题目占位：`AMSNetV2: 一种轻量级多尺度时频网络用于 SisFall 的跌倒检测`
- 摘要占位（约 150–200 词）：需覆盖任务、方法（TFCL + 动态卷积/频域自适应模块 + 轻量化 1.65M 参数）、数据集（SisFall，LOSO）、核心指标（98.04% 准确率，100% 跌倒检出率，Macro F1 97.96%），以及边缘部署动机。

## Introduction 提纲
- 痛点：老年人跌倒检测的重要性、现有方法在准确率/检出率/模型体量上的不足。
- 贡献（可直接落在摘要与引言结尾）：
  1) AMSNetV2 在 SisFall 上达到 98.04% Acc / 100% 跌倒检出率 / 97.96% Macro F1（LOSO）。
  2) 引入分层时频对比学习（TFCL）与动态卷积核选择（DKS）+ 频域自适应注意力（FAA）提升时频特征判别力。
  3) 轻量化设计（1.65M 参数）为边缘部署铺路；将提供推理延迟与内存占用评估（占位：待测设备与结果）。

## Methods 要点（需在正稿细化）
- 模型：AMSNetV2（核心模块：TFCL、DKS、FAA，多尺度时频融合）；参数量 1.65M。
- 训练：CrossEntropy（带 class weight）、TFCL 辅助损失、Center Loss；Batch size 96；Epoch 50；Seeds 42/123；LOSO 12 折。
- 优化器/学习率/调度器占位：`[待补齐具体 optimizer、lr、scheduler 配置]`
- 数据增广占位：`[待列出 noise_std、time_shift、scale_range 等最终使用项]`
- 代码与框架版本占位：`[待写明 torch 版本、CUDA 版本等]`

## Experimental Setup
- 数据：SisFall（公开数据，采样率 50 Hz；活动/跌倒类别需写清；LOSO 划分：每个受试者为一折，12 折）。
- 硬件：RTX 4090 16 GB；OS/CPU 占位：`[待补全]`。
- Baseline 列表（同一预处理与指标）：
  - AMSNetV2（ours）：Acc 98.04%，Macro F1 97.96%，Sensitivity 98.25%，Specificity 97.67%，Fall Detection 100%，Params 1.65M。
  - ResNet：Acc 95.13%，Macro F1 94.95%，Sensitivity 94.70%，Specificity 95.16%，Fall Detection 100%，Params 0.01M，`outputs/stage1_resnet_final/`。
  - LSTM：Acc 95.02%，Macro F1 94.85%，Sensitivity 94.70%，Specificity 95.01%，Fall Detection 100%，`outputs/stage1_lstm_final/`。
  - TCN：Acc ≈95.0%，Macro F1 ≈94.8%，Fall Detection 100%，`outputs/stage1_tcn_final/`。
  - InceptionTime：Acc ≈94.8%，Macro F1 ≈94.6%，Fall Detection 100%，`outputs/stage1_inceptiontime_final/`。
  - Transformer：Acc ≈94.5%，Macro F1 ≈94.3%，Fall Detection 100%，`outputs/stage1_transformer_final/`。

## Results（需配合表格与图）
- 计划的表格/图：
  - 总体结果表（均值 ± CI，含 Acc/Macro F1/Sensitivity/Specificity/检出率/参数量/推理延迟占位）。
  - per-fold 结果表（LOSO 12 折；占位：待生成 CSV 和表格）。
  - 混淆矩阵、ROC/PR 曲线、训练曲线、t-SNE/Grad-CAM（占位：待生成）。
- 文字小结（可直接用于稿件）：
  - AMSNetV2 在 LOSO 上显著领先第二名 ResNet，Acc 提升约 +2.9%，检出率保持 100%。
  - 所有基线均实现 100% 跌倒检出率，AMSNetV2 在总体指标和模型体量的平衡上最佳。
  - 轻量化优势：1.65M 参数，相比多数时频模型更小；推理延迟/内存占用待补测。

## Ablation Studies（正在跑，结果占位）
- 已在跑：No_TFCL、No_DKS、No_FAA；No_MSPA 尚未出结果。
- 需要的表格与描述占位：
  - Ablation 总表（Acc/Macro F1/Fall F1/参数量，对比 AMSNetV2 完整版）。
  - 噪声/掉包/采样率鲁棒性曲线占位：`[待补充实验并绘图]`。
  - 统计显著性检验占位（paired test vs baselines，95% CI）：`[待补充]`。
- 临时进展提示（非最终稿件用语，可删）：No_TFCL/No_DKS/No_FAA 仍在训练，No_MSPA 未推进；需等待最终 per-fold 结果。

## Edge / Deployment Evaluation（占位）
- 需给出：目标设备（如 Jetson / 手机 / 树莓派）型号，单帧/窗口推理延迟（ms）、内存占用（MB）、功耗（如可测）、FLOPs 与参数量。
- 占位结果：`[待测设备: ___；batch/window 设置: ___；延迟/内存/功耗数据: ___]`

## Supplementary & 代码/数据
- Supplementary 计划：per-fold CSV、训练/验证曲线、完整混淆矩阵、超参搜索表、更多可视化。
- 代码/模型：GitHub 仓库 + DOI（Zenodo）占位；提供 `requirements.txt` / `environment.yml` / Dockerfile。
- Data availability：SisFall 为公开数据集，需在文中给出引用与链接；如有自采或合并数据需声明许可。

## Reproducibility Manifest（占位）
- code_version（git commit hash）：`[待填]`
- seeds：训练 42/123；如有额外种子请补齐。
- 硬件：RTX 4090；CPU/内存/OS 版本占位。
- 运行命令：`python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 --epochs 50 --batch-size 96 --lr 0.001 --num-workers 4 --amp --weighted-loss --out-dir ./outputs/stage1_amsv2_final`（优化器/调度器/增广参数待与最终配置对齐）。
- 评估脚本/命令占位：`[待填 per-fold 汇总与图表生成命令]`

## Discussion & Limitations（占位）
- 数据集偏差、实验室场景 vs 真实场景的差距，误报成本，跨设备泛化。
- 后续工作：跨数据集迁移、噪声鲁棒性、边缘端优化/量化、在线检测延迟优化。

---
待补充项已用占位标记，请在完成对应实验/测量后替换。
