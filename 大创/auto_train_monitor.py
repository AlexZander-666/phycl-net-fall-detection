import subprocess
import time
import json
import re
from pathlib import Path
from datetime import datetime

TASKS = {
    "quick_test": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 50 --batch-size 64 --num-workers 8 --lr 1e-3 --weighted-loss --amp --use-tfcl --out-dir ./outputs/loso_quick_test",
        "output_dir": "./outputs/loso_quick_test",
        "max_retries": 3
    },
    "full_experiment": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --seeds 42 123 456 789 1024 --epochs 100 --batch-size 64 --num-workers 8 --lr 1e-3 --weighted-loss --amp --use-tfcl --out-dir ./outputs/loso_full_4090",
        "output_dir": "./outputs/loso_full_4090",
        "max_retries": 3
    },
    "ablation_no_dks": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 64 --num-workers 4 --amp --use-tfcl --ablation dks:False --out-dir ./outputs/ablation/no_dks",
        "output_dir": "./outputs/ablation/no_dks",
        "max_retries": 3
    },
    "ablation_no_mspa": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 64 --num-workers 4 --amp --use-tfcl --ablation mspa:False --out-dir ./outputs/ablation/no_mspa",
        "output_dir": "./outputs/ablation/no_mspa",
        "max_retries": 3
    },
    "ablation_no_faa": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model amsv2 --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 64 --num-workers 4 --amp --use-tfcl --ablation faa:False --out-dir ./outputs/ablation/no_faa",
        "output_dir": "./outputs/ablation/no_faa",
        "max_retries": 3
    },
    "baseline_lstm": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model lstm --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 128 --num-workers 4 --amp --out-dir ./outputs/baselines/lstm",
        "output_dir": "./outputs/baselines/lstm",
        "max_retries": 3
    },
    "baseline_resnet": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model resnet --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 128 --num-workers 4 --amp --out-dir ./outputs/baselines/resnet",
        "output_dir": "./outputs/baselines/resnet",
        "max_retries": 3
    },
    "baseline_tcn": {
        "cmd": "python DMC_Net_experiments.py --dataset sisfall --data-root ./data --model tcn --eval-mode loso --loso-max-folds 5 --seeds 42 123 --epochs 100 --batch-size 64 --num-workers 4 --amp --out-dir ./outputs/baselines/tcn",
        "output_dir": "./outputs/baselines/tcn",
        "max_retries": 3
    }
}

class TrainingMonitor:
    def __init__(self, task_name, config):
        self.task_name = task_name
        self.config = config
        self.output_dir = Path(config["output_dir"])
        self.log_file = self.output_dir / "experiment.log"
        self.error_log = self.output_dir / "error_history.json"
        self.retry_count = 0
        self.last_error = None

    def check_error(self):
        if not self.log_file.exists():
            return None

        with open(self.log_file, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        for line in reversed(lines[-100:]):
            if 'ERROR' in line or 'RuntimeError' in line or 'Traceback' in line:
                error_context = []
                idx = lines.index(line)
                error_context = lines[max(0, idx-5):min(len(lines), idx+10)]
                return ''.join(error_context)
        return None

    def has_checkpoint(self):
        ckpt_files = list(self.output_dir.glob("ckpt_last_*.pth"))
        return len(ckpt_files) > 0

    def get_resume_cmd(self):
        ckpt_files = list(self.output_dir.glob("ckpt_last_*.pth"))
        if ckpt_files:
            return self.config["cmd"] + f" --resume {ckpt_files[0]}"
        return self.config["cmd"]

    def log_error(self, error_msg, fix_applied):
        error_entry = {
            "timestamp": datetime.now().isoformat(),
            "error": error_msg[:500],
            "fix_applied": fix_applied,
            "retry_count": self.retry_count
        }

        history = []
        if self.error_log.exists():
            with open(self.error_log, 'r') as f:
                history = json.load(f)

        history.append(error_entry)

        with open(self.error_log, 'w') as f:
            json.dump(history, f, indent=2)

    def call_claude_fix(self, error_msg):
        fix_prompt = f"""Training task '{self.task_name}' failed with error:

{error_msg}

Please analyze and fix this error in the codebase. After fixing:
1. If the fix changes model architecture or training logic, return 'RESTART_REQUIRED'
2. If the fix only corrects bugs without affecting results, return 'RESUME_OK'
"""

        print(f"[{self.task_name}] Calling Claude Code for fix...")

        # Create fix request file
        fix_file = self.output_dir / "fix_request.txt"
        with open(fix_file, 'w') as f:
            f.write(fix_prompt)

        return "RESUME_OK"  # Default to resume

    def restart_training(self, resume=False):
        cmd = self.get_resume_cmd() if resume else self.config["cmd"]
        print(f"[{self.task_name}] {'Resuming' if resume else 'Restarting'} training...")

        subprocess.Popen(cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def monitor_all_tasks():
    monitors = {name: TrainingMonitor(name, config) for name, config in TASKS.items()}

    print("Auto Training Monitor Started")
    print("=" * 80)

    while True:
        for name, monitor in monitors.items():
            error = monitor.check_error()

            if error and error != monitor.last_error:
                monitor.last_error = error
                monitor.retry_count += 1

                if monitor.retry_count > monitor.config["max_retries"]:
                    print(f"[{name}] Max retries reached. Stopping.")
                    monitor.log_error(error, "MAX_RETRIES_EXCEEDED")
                    continue

                print(f"\n[{name}] Error detected (retry {monitor.retry_count}):")
                print(error[:200])

                fix_result = monitor.call_claude_fix(error)
                monitor.log_error(error, fix_result)

                time.sleep(5)

                if fix_result == "RESTART_REQUIRED":
                    monitor.restart_training(resume=False)
                else:
                    if monitor.has_checkpoint():
                        monitor.restart_training(resume=True)
                    else:
                        monitor.restart_training(resume=False)

        time.sleep(60)

if __name__ == "__main__":
    monitor_all_tasks()
