# Paper report (auto-generated)

## Runs included
- AMSNetV2 (`大创\outputs\stage1_amsv2_final`)
- InceptionTime (`大创\outputs\stage1_inceptiontime_final`)
- TCN (`大创\outputs\stage1_tcn_final`)
- Transformer (`大创\outputs\stage1_transformer_final`)
- ResNet (`大创\outputs\stage1_resnet_final`)
- LSTM (`大创\outputs\stage1_lstm_final`)
- No MSPA (fixed) (`大创\outputs\rerun_ablation_no_mspa_final`)
- No TFCL (fixed) (`大创\outputs\rerun_ablation_no_tfcl_final`)

## Efficiency claim
- No MSPA (fixed): params 1.049M vs AMSNetV2 1.657M (36.7% drop); Accuracy Δ=+0.0017, Macro-F1 Δ=+0.0017.

## TFCL claim
- ROC_AUC: Δ=-0.0008, p=0.0342
- PR_AUC: Δ=-0.0006, p=0.0269

## Robustness (AMSNetV2 fall_recall)
- Worst subjects: SA02: 0.912, SA11: 0.929, SA01: 0.956
- 25th percentile fall_recall: 0.966

## Safety metrics (paper table)
- AMSNetV2: TPR@FPR1=0.9602, FPR@TPR95=0.0082
- InceptionTime: TPR@FPR1=0.9552, FPR@TPR95=0.0090
- LSTM: TPR@FPR1=0.7644, FPR@TPR95=0.0518
- No MSPA (fixed): TPR@FPR1=0.9632, FPR@TPR95=0.0072
- No TFCL (fixed): TPR@FPR1=0.9545, FPR@TPR95=0.0091
- ResNet: TPR@FPR1=0.8041, FPR@TPR95=0.0479
- TCN: TPR@FPR1=0.9338, FPR@TPR95=0.0138
- Transformer: TPR@FPR1=0.8298, FPR@TPR95=0.0419

## Stop-line checks
- Run completeness: PASS

## Figures
- fig_pareto_params_accuracy.png: present
- fig_subject_box_fall_recall.png: present
- fig_roc_pr.png: present
- fig_calibration.png: present