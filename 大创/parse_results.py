#!/usr/bin/env python3
"""Parse final results from ResNet and TCN logs"""
import json

def parse_final_results(log_path, model_name):
    """Parse final summary JSON from experiment log"""
    try:
        with open(log_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Find "Final Summary: {" line
        json_start = None
        for i in range(len(lines)-1, -1, -1):
            if 'Final Summary: {' in lines[i]:
                json_start = i
                break

        if json_start is None:
            print(f"{model_name}: No Final Summary found in log")
            return None

        # Extract JSON string - remove everything before the '{'
        json_str = ''.join(lines[json_start:])
        # Find the first '{' and extract from there
        brace_idx = json_str.find('{')
        if brace_idx >= 0:
            json_str = json_str[brace_idx:].strip()
        else:
            print(f"{model_name}: Cannot find opening brace in Final Summary")
            return None
        result = json.loads(json_str)

        print(f"\n{'='*60}")
        print(f"{model_name} Final Results (LOSO 12 folds × 2 seeds)")
        print(f"{'='*60}")
        print(f"Accuracy:    {result.get('accuracy_mean', 0):.4f} ± {result.get('accuracy_std', 0):.4f}")
        print(f"Macro F1:    {result.get('macro_f1_mean', 0):.4f} ± {result.get('macro_f1_std', 0):.4f}")
        print(f"Fall F1:     {result.get('fall_f1_mean', 0):.4f} ± {result.get('fall_f1_std', 0):.4f}")
        print(f"Sensitivity: {result.get('sensitivity_mean', 0):.4f} ± {result.get('sensitivity_std', 0):.4f}")
        print(f"Specificity: {result.get('specificity_mean', 0):.4f} ± {result.get('specificity_std', 0):.4f}")
        print(f"ROC AUC:     {result.get('roc_auc_mean', 0):.4f} ± {result.get('roc_auc_std', 0):.4f}")

        # Print 95% CI
        if 'accuracy_95ci' in result:
            print(f"\n95% Confidence Intervals:")
            print(f"  Accuracy:  [{result.get('accuracy_mean', 0) - result.get('accuracy_95ci', 0):.4f}, "
                  f"{result.get('accuracy_mean', 0) + result.get('accuracy_95ci', 0):.4f}]")
            print(f"  Macro F1:  [{result.get('macro_f1_mean', 0) - result.get('macro_f1_95ci', 0):.4f}, "
                  f"{result.get('macro_f1_mean', 0) + result.get('macro_f1_95ci', 0):.4f}]")

        return result

    except Exception as e:
        print(f"{model_name}: Error parsing results - {e}")
        return None

if __name__ == '__main__':
    resnet_results = parse_final_results('outputs/stage1_resnet_final/experiment.log', 'ResNet1D')
    tcn_results = parse_final_results('outputs/stage1_tcn_final/experiment.log', 'TCN')

    # Compare
    if resnet_results and tcn_results:
        print(f"\n{'='*60}")
        print("Performance Comparison")
        print(f"{'='*60}")
        print(f"{'Metric':<20} {'ResNet1D':<20} {'TCN':<20}")
        print(f"{'-'*60}")
        for metric in ['accuracy_mean', 'macro_f1_mean', 'fall_f1_mean', 'sensitivity_mean', 'specificity_mean']:
            r_val = resnet_results.get(metric, 0)
            t_val = tcn_results.get(metric, 0)
            winner = '🏆' if r_val > t_val else ('🏆' if t_val > r_val else '=')
            print(f"{metric.replace('_mean', ''):<20} {r_val:.4f} {winner if r_val > t_val else ' ':<8} "
                  f"{t_val:.4f} {winner if t_val > r_val else ''}")
