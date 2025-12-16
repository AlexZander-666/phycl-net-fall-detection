import sys
import re
from pathlib import Path

ERROR_PATTERNS = {
    "dimension_mismatch": {
        "pattern": r"size of tensor a \((\d+)\) must match.*tensor b \((\d+)\)",
        "fix": "adjust_input_channels"
    },
    "oom": {
        "pattern": r"CUDA out of memory|OutOfMemoryError",
        "fix": "reduce_batch_size"
    },
    "missing_module": {
        "pattern": r"No module named|ImportError",
        "fix": "install_dependency"
    },
    "checkpoint_mismatch": {
        "pattern": r"size mismatch|unexpected key",
        "fix": "restart_from_scratch"
    }
}

def analyze_error(error_msg):
    for error_type, info in ERROR_PATTERNS.items():
        if re.search(info["pattern"], error_msg, re.IGNORECASE):
            return error_type, info["fix"]
    return "unknown", "manual_intervention"

def fix_dimension_mismatch(error_msg, task_config):
    match = re.search(r"size of tensor a \((\d+)\) must match.*tensor b \((\d+)\)", error_msg)
    if match:
        size_a, size_b = match.groups()
        print(f"Detected dimension mismatch: {size_a} vs {size_b}")

        if "tcn" in task_config["cmd"]:
            print("Fixing TCN input channel configuration...")
            # TCN expects input_channels parameter
            if "--in-channels" not in task_config["cmd"]:
                task_config["cmd"] += " --in-channels 3"
                return "RESUME_OK"

    return "RESTART_REQUIRED"

def fix_oom(error_msg, task_config):
    print("Reducing batch size due to OOM...")
    cmd = task_config["cmd"]

    match = re.search(r"--batch-size (\d+)", cmd)
    if match:
        current_bs = int(match.group(1))
        new_bs = max(4, current_bs // 2)
        task_config["cmd"] = cmd.replace(f"--batch-size {current_bs}", f"--batch-size {new_bs}")
        print(f"Batch size reduced: {current_bs} -> {new_bs}")
        return "RESTART_REQUIRED"

    return "MANUAL_INTERVENTION"

def apply_fix(error_msg, task_name, task_config):
    error_type, fix_method = analyze_error(error_msg)

    print(f"Error Type: {error_type}")
    print(f"Fix Method: {fix_method}")

    if fix_method == "adjust_input_channels":
        return fix_dimension_mismatch(error_msg, task_config)
    elif fix_method == "reduce_batch_size":
        return fix_oom(error_msg, task_config)
    elif fix_method == "restart_from_scratch":
        return "RESTART_REQUIRED"
    else:
        return "MANUAL_INTERVENTION"

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python auto_fix_handler.py <task_name> <error_log_file>")
        sys.exit(1)

    task_name = sys.argv[1]
    error_file = Path(sys.argv[2])

    if not error_file.exists():
        print(f"Error file not found: {error_file}")
        sys.exit(1)

    with open(error_file, 'r') as f:
        error_msg = f.read()

    result = apply_fix(error_msg, task_name, {})
    print(f"Fix Result: {result}")
