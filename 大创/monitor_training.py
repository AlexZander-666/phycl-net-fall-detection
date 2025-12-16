import subprocess
import time
from pathlib import Path

tasks = {
    "Quick Test": "./outputs/loso_quick_test",
    "Full Experiment": "./outputs/loso_full_4090",
    "Ablation: No DKS": "./outputs/ablation/no_dks",
    "Ablation: No MSPA": "./outputs/ablation/no_mspa",
    "Ablation: No FAA": "./outputs/ablation/no_faa",
    "Baseline: LSTM": "./outputs/baselines/lstm",
    "Baseline: ResNet": "./outputs/baselines/resnet",
    "Baseline: TCN": "./outputs/baselines/tcn",
}

print("=" * 80)
print("Training Tasks Monitor")
print("=" * 80)

for name, path in tasks.items():
    log_file = Path(path) / "experiment.log"
    if log_file.exists():
        with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()
            last_lines = [l.strip() for l in lines[-3:] if l.strip()]
            status = "[Running]" if last_lines else "[Starting]"
            print(f"\n{name}: {status}")
            for line in last_lines[-2:]:
                print(f"  {line[:100]}")
    else:
        print(f"\n{name}: [Not Started]")

print("\n" + "=" * 80)
result = subprocess.run(['nvidia-smi', '--query-gpu=utilization.gpu,memory.used,memory.total', '--format=csv,noheader'],
                       capture_output=True, text=True)
print(f"GPU Status: {result.stdout.strip()}")
print("=" * 80)
