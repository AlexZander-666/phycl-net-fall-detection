#!/usr/bin/env python3
"""Analyze ResNet and TCN final results - Fixed version"""
import json
import statistics

def analyze_loso_results(model_dir, model_name):
    """Analyze LOSO results from JSON files"""
    try:
        # Load both seed results
        with open(f'{model_dir}/loso_results_seed42.json', 'r') as f:
            results_42 = json.load(f)

        with open(f'{model_dir}/loso_results_seed123.json', 'r') as f:
            results_123 = json.load(f)

        print(f"\n{'='*70}")
        print(f"{model_name} - LOSO Cross-Validation Results (12 folds)")
        print(f"{'='*70}")

        # Extract summaries
        summary_42 = results_42['summary']
        summary_123 = results_123['summary']

        # Define metrics to display
        metrics_keys = ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']

        print(f"\n--- Seed 42 Summary ---")
        for key in metrics_keys:
            mean_key = f'{key}_mean'
            std_key = f'{key}_std'
            ci_lower_key = f'{key}_ci_lower'
            ci_upper_key = f'{key}_ci_upper'
            if mean_key in summary_42:
                mean = summary_42[mean_key]
                std = summary_42.get(std_key, 0)
                ci_lower = summary_42.get(ci_lower_key, mean)
                ci_upper = summary_42.get(ci_upper_key, mean)
                print(f"{key:15}: {mean:.4f} +/- {std:.4f}  (95% CI: [{ci_lower:.4f}, {ci_upper:.4f}])")

        print(f"\n--- Seed 123 Summary ---")
        for key in metrics_keys:
            mean_key = f'{key}_mean'
            std_key = f'{key}_std'
            ci_lower_key = f'{key}_ci_lower'
            ci_upper_key = f'{key}_ci_upper'
            if mean_key in summary_123:
                mean = summary_123[mean_key]
                std = summary_123.get(std_key, 0)
                ci_lower = summary_123.get(ci_lower_key, mean)
                ci_upper = summary_123.get(ci_upper_key, mean)
                print(f"{key:15}: {mean:.4f} +/- {std:.4f}  (95% CI: [{ci_lower:.4f}, {ci_upper:.4f}])")

        # Calculate overall (mean of 2 seeds)
        print(f"\n--- Overall (Mean across 2 seeds) ---")
        overall = {}
        for key in metrics_keys:
            mean_key = f'{key}_mean'
            if mean_key in summary_42 and mean_key in summary_123:
                val_42 = summary_42[mean_key]
                val_123 = summary_123[mean_key]
                mean_val = (val_42 + val_123) / 2
                std_val = statistics.stdev([val_42, val_123])
                overall[key] = mean_val
                print(f"{key:15}: {mean_val:.4f} +/- {std_val:.4f}")

        return {
            'seed42': summary_42,
            'seed123': summary_123,
            'overall': overall
        }

    except Exception as e:
        print(f"Error analyzing {model_name}: {e}")
        import traceback
        traceback.print_exc()
        return None

def check_inceptiontime_encoding():
    """Check InceptionTime log encoding issues"""
    print(f"\n{'='*70}")
    print("InceptionTime Log Encoding Analysis")
    print(f"{'='*70}")

    log_path = 'outputs/stage1_inceptiontime_final/experiment.log'

    try:
        # Check file existence
        import os
        if not os.path.exists(log_path):
            print(f"Log file not found: {log_path}")
            return

        # Try reading with different encodings
        successful_encoding = None
        for encoding in ['utf-8', 'latin-1', 'cp1252', 'gbk', 'utf-16']:
            try:
                with open(log_path, 'r', encoding=encoding, errors='ignore') as f:
                    content = f.read()
                    lines = content.split('\n')
                    print(f"\nSuccessfully read with {encoding} encoding (ignoring errors)")
                    print(f"   Total lines: {len(lines)}")
                    print(f"   File size: {len(content)} bytes")

                    # Find last INFO lines
                    info_lines = [l for l in lines if 'INFO' in l]
                    if info_lines:
                        print(f"\n   Last 5 INFO lines:")
                        for line in info_lines[-5:]:
                            print(f"   {line[:100]}")
                    successful_encoding = encoding
                    break
            except Exception as e:
                print(f"Failed with {encoding}: {str(e)[:100]}")

        # Check for non-ASCII characters causing issues
        with open(log_path, 'rb') as f:
            raw_content = f.read()
            file_size = len(raw_content)
            non_ascii_positions = [i for i, b in enumerate(raw_content) if b > 127]

            if non_ascii_positions:
                print(f"\nFound {len(non_ascii_positions)} non-ASCII bytes in file")
                print(f"   First problematic byte at position: {non_ascii_positions[0]}")
                print(f"   Byte value: 0x{raw_content[non_ascii_positions[0]]:02x}")

                # Show context around position 2456 (the error position)
                problem_pos = 2456
                if problem_pos < file_size:
                    context = raw_content[max(0, problem_pos-30):min(file_size, problem_pos+30)]
                    print(f"\n   Context around position 2456:")
                    print(f"   {context}")
                    print(f"   Problematic byte: 0x{raw_content[problem_pos]:02x}")

            # Check training status from log
            if successful_encoding:
                print(f"\nInceptionTime Training Status:")
                content_str = raw_content.decode(successful_encoding, errors='ignore')
                if 'loso_' in content_str:
                    import re
                    folds = re.findall(r'loso_(SA\d+)', content_str)
                    if folds:
                        print(f"   Current fold: {folds[-1]}")
                    epochs = re.findall(r'Ep (\d+):', content_str)
                    if epochs:
                        print(f"   Current epoch: {epochs[-1]}")
                    val_f1 = re.findall(r'Val_F1=([0-9.]+)', content_str)
                    if val_f1:
                        print(f"   Latest Val_F1: {val_f1[-1]}")

    except Exception as e:
        print(f"Error checking InceptionTime log: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    # Analyze ResNet
    print("\n" + "="*70)
    print("ANALYZING BASELINE MODEL RESULTS")
    print("="*70)

    resnet_results = analyze_loso_results('outputs/stage1_resnet_final', 'ResNet1D')

    # Analyze TCN
    tcn_results = analyze_loso_results('outputs/stage1_tcn_final', 'TCN')

    # Compare if both successful
    if resnet_results and tcn_results:
        print(f"\n{'='*70}")
        print("Performance Comparison (Overall Mean across 2 seeds)")
        print(f"{'='*70}")
        print(f"{'Metric':<20} {'ResNet1D':<15} {'TCN':<15} {'Winner'}")
        print(f"{'-'*70}")

        for metric in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
            r_val = resnet_results['overall'].get(metric, 0)
            t_val = tcn_results['overall'].get(metric, 0)
            if r_val > t_val:
                winner = 'ResNet'
                winner_marker = ' <--'
            elif t_val > r_val:
                winner = 'TCN'
                winner_marker = ''
            else:
                winner = 'Tie'
                winner_marker = ''

            if r_val > t_val:
                print(f"{metric:<20} {r_val:.4f} <---    {t_val:.4f}          {winner}")
            elif t_val > r_val:
                print(f"{metric:<20} {r_val:.4f}          {t_val:.4f} <---    {winner}")
            else:
                print(f"{metric:<20} {r_val:.4f}          {t_val:.4f}          {winner}")

        # Calculate difference
        print(f"\n{'='*70}")
        print("Performance Difference (ResNet - TCN)")
        print(f"{'='*70}")
        for metric in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
            r_val = resnet_results['overall'].get(metric, 0)
            t_val = tcn_results['overall'].get(metric, 0)
            diff = r_val - t_val
            diff_pct = (diff / t_val * 100) if t_val != 0 else 0
            print(f"{metric:<20} {diff:+.4f} ({diff_pct:+.2f}%)")

    # Check InceptionTime encoding
    check_inceptiontime_encoding()

    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)
