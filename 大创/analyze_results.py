#!/usr/bin/env python3
"""Analyze ResNet and TCN final results"""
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
        print(f"{model_name} - LOSO Cross-Validation Results")
        print(f"{'='*70}")

        # Check structure
        print(f"Seed 42 structure keys: {list(results_42.keys())}")
        print(f"Seed 123 structure keys: {list(results_123.keys())}")

        # Extract summary if exists
        if 'summary' in results_42:
            summary_42 = results_42['summary']
            summary_123 = results_123['summary']

            print(f"\n--- Seed 42 Summary ---")
            for key in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
                if key in summary_42:
                    print(f"{key:15}: {summary_42[key]:.4f}")

            print(f"\n--- Seed 123 Summary ---")
            for key in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
                if key in summary_123:
                    print(f"{key:15}: {summary_123[key]:.4f}")

            # Calculate overall
            print(f"\n--- Overall (Mean of 2 seeds) ---")
            for key in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
                if key in summary_42 and key in summary_123:
                    mean_val = (summary_42[key] + summary_123[key]) / 2
                    std_val = statistics.stdev([summary_42[key], summary_123[key]])
                    print(f"{key:15}: {mean_val:.4f} ± {std_val:.4f}")

            return {
                'seed42': summary_42,
                'seed123': summary_123,
                'overall': {k: (summary_42[k] + summary_123[k])/2
                           for k in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']
                           if k in summary_42 and k in summary_123}
            }

        # If folds exists, calculate from individual folds
        elif 'folds' in results_42:
            print("\nCalculating from individual fold results...")
            folds_42 = results_42['folds']
            folds_123 = results_123['folds']

            # Extract metrics from all folds
            metrics = {}
            for seed_name, folds in [('seed42', folds_42), ('seed123', folds_123)]:
                print(f"\n{seed_name}: {len(folds)} folds")
                for fold_name, fold_result in folds.items():
                    print(f"  {fold_name}: macro_f1 = {fold_result.get('macro_f1', 'N/A')}")

        return None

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
        # Try reading with different encodings
        for encoding in ['utf-8', 'latin-1', 'cp1252', 'gbk']:
            try:
                with open(log_path, 'r', encoding=encoding) as f:
                    content = f.read()
                    lines = content.split('\n')
                    print(f"\n✅ Successfully read with {encoding} encoding")
                    print(f"   Total lines: {len(lines)}")
                    print(f"   File size: {len(content)} bytes")

                    # Find last INFO line
                    last_info_lines = [l for l in lines if 'INFO' in l][-5:]
                    print(f"\n   Last 5 INFO lines:")
                    for line in last_info_lines:
                        print(f"   {line[:120]}")

                    break
            except UnicodeDecodeError as e:
                print(f"❌ Failed with {encoding}: {str(e)[:100]}")

        # Check for non-ASCII characters
        with open(log_path, 'rb') as f:
            raw_content = f.read()
            non_ascii = [i for i, b in enumerate(raw_content) if b > 127]
            if non_ascii:
                print(f"\n⚠️  Found {len(non_ascii)} non-ASCII bytes")
                print(f"   First occurrence at position: {non_ascii[0]}")
                print(f"   Byte value: 0x{raw_content[non_ascii[0]]:02x}")
                print(f"   Context: {raw_content[max(0, non_ascii[0]-20):non_ascii[0]+20]}")

    except Exception as e:
        print(f"Error checking InceptionTime log: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    # Analyze ResNet
    resnet_results = analyze_loso_results('outputs/stage1_resnet_final', 'ResNet1D')

    # Analyze TCN
    tcn_results = analyze_loso_results('outputs/stage1_tcn_final', 'TCN')

    # Compare if both successful
    if resnet_results and tcn_results:
        print(f"\n{'='*70}")
        print("Performance Comparison (Overall Mean)")
        print(f"{'='*70}")
        print(f"{'Metric':<20} {'ResNet1D':<20} {'TCN':<20} {'Winner'}")
        print(f"{'-'*70}")

        for metric in ['accuracy', 'macro_f1', 'fall_f1', 'sensitivity', 'specificity']:
            r_val = resnet_results['overall'].get(metric, 0)
            t_val = tcn_results['overall'].get(metric, 0)
            winner = 'ResNet' if r_val > t_val else ('TCN' if t_val > r_val else 'Tie')
            print(f"{metric:<20} {r_val:.4f}{' '*13} {t_val:.4f}{' '*13} {winner}")

    # Check InceptionTime encoding
    check_inceptiontime_encoding()
