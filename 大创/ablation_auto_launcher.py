#!/usr/bin/env python3
"""
Ablation Auto Launcher - 自动消融实验启动器

监控当前运行的训练实验，当一个完成时自动启动队列中的下一个消融实验。

使用方法:
    python ablation_auto_launcher.py

功能:
    1. 监控指定目录下的experiment.log文件
    2. 检测"Final Summary"标志判断实验是否完成
    3. 自动启动队列中的下一个消融实验
    4. 支持GPU显存检查，避免OOM
"""

import os
import sys
import time
import subprocess
import logging
import json
from datetime import datetime
from pathlib import Path

# 配置
BASE_DIR = Path(__file__).parent
OUTPUT_BASE = BASE_DIR / "outputs"
LOG_FILE = BASE_DIR / "ablation_auto_launcher.log"
CHECK_INTERVAL = 60  # 检查间隔（秒）
MIN_GPU_FREE_MB = 4000  # 最小可用GPU显存（MB）

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# 消融实验队列定义
# 格式: (实验名称, 输出目录, 额外参数)
ABLATION_QUEUE = [
    # 已在运行的实验（用于监控）
    ("No_TFCL", "ablation_no_tfcl", "--weighted-loss"),
    ("No_DKS", "ablation_no_dks", "--use-tfcl --ablation dks:False --weighted-loss"),
    ("No_FAA", "ablation_no_faa", "--use-tfcl --ablation faa:False --weighted-loss"),
    # 待运行的实验
    ("No_MSPA", "ablation_no_mspa", "--use-tfcl --ablation mspa:False --weighted-loss"),
    ("Time_Only", "ablation_time_only", "--use-tfcl --ablation freq_only --weighted-loss"),
    ("Freq_Only", "ablation_freq_only", "--use-tfcl --ablation time_only --weighted-loss"),
    ("No_Center", "ablation_no_center", "--use-tfcl --ablation center:False --weighted-loss"),
]

# 基础训练命令
BASE_CMD = (
    'python DMC_Net_experiments.py '
    '--dataset sisfall --data-root ./data --model amsv2 '
    '--eval-mode loso --seeds 42 123 --epochs 50 '
    '--batch-size 96 --lr 0.001 --num-workers 4 --amp '
)


def get_gpu_free_memory():
    """获取GPU可用显存（MB）"""
    try:
        result = subprocess.run(
            ['nvidia-smi', '--query-gpu=memory.free', '--format=csv,noheader,nounits'],
            capture_output=True, text=True, timeout=10
        )
        if result.returncode == 0:
            free_mb = int(result.stdout.strip().split('\n')[0])
            return free_mb
    except Exception as e:
        logger.warning(f"无法获取GPU显存信息: {e}")
    return 0


def is_experiment_completed(out_dir):
    """检查实验是否完成（通过查找Final Summary）"""
    log_path = OUTPUT_BASE / out_dir / "experiment.log"
    if not log_path.exists():
        return False

    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
            return "Final Summary:" in content
    except Exception as e:
        logger.warning(f"读取日志失败 {log_path}: {e}")
        return False


def is_experiment_running(out_dir):
    """检查实验是否正在运行"""
    log_path = OUTPUT_BASE / out_dir / "experiment.log"
    if not log_path.exists():
        return False

    # 检查日志文件最后修改时间（20分钟内有更新视为运行中，因为每个epoch约15分钟）
    try:
        mtime = log_path.stat().st_mtime
        age_minutes = (time.time() - mtime) / 60
        return age_minutes < 20
    except Exception:
        return False


def get_experiment_progress(out_dir):
    """获取实验进度"""
    log_path = OUTPUT_BASE / out_dir / "experiment.log"
    if not log_path.exists():
        return "未开始"

    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            lines = f.readlines()

        # 查找最后的进度信息
        current_fold = "?"
        current_seed = "?"
        current_epoch = "?"

        for line in reversed(lines):
            if "[loso_" in line and "Ep " in line:
                # 解析: [loso_SA05] Seed 42 | Ep 13
                import re
                match = re.search(r'\[loso_(SA\d+)\].*Seed (\d+).*Ep (\d+)', line)
                if match:
                    current_fold = match.group(1)
                    current_seed = match.group(2)
                    current_epoch = match.group(3)
                    break

        if "Final Summary:" in ''.join(lines[-50:]):
            return "已完成"

        return f"{current_fold} Seed{current_seed} Ep{current_epoch}"
    except Exception:
        return "未知"


def start_experiment(name, out_dir, extra_args):
    """启动实验"""
    full_out_dir = OUTPUT_BASE / out_dir
    full_out_dir.mkdir(parents=True, exist_ok=True)

    cmd = f"{BASE_CMD} {extra_args} --out-dir {full_out_dir}"
    log_file = OUTPUT_BASE / f"{out_dir}.log"

    logger.info(f"启动实验: {name}")
    logger.info(f"命令: {cmd}")

    try:
        # 使用subprocess启动后台进程
        with open(log_file, 'w', encoding='utf-8') as f:
            process = subprocess.Popen(
                cmd,
                shell=True,
                cwd=str(BASE_DIR),
                stdout=f,
                stderr=subprocess.STDOUT,
                start_new_session=True
            )

        logger.info(f"实验 {name} 已启动，PID: {process.pid}")
        return True
    except Exception as e:
        logger.error(f"启动实验失败: {e}")
        return False


def get_queue_status():
    """获取队列状态"""
    status = []
    for name, out_dir, _ in ABLATION_QUEUE:
        if is_experiment_completed(out_dir):
            state = "已完成"
        elif is_experiment_running(out_dir):
            state = f"运行中 ({get_experiment_progress(out_dir)})"
        elif (OUTPUT_BASE / out_dir / "experiment.log").exists():
            state = f"已停止 ({get_experiment_progress(out_dir)})"
        else:
            state = "待启动"
        status.append((name, out_dir, state))
    return status


def find_next_experiment():
    """找到下一个需要启动的实验"""
    for name, out_dir, extra_args in ABLATION_QUEUE:
        if not is_experiment_completed(out_dir) and not is_experiment_running(out_dir):
            # 检查是否有日志文件（可能是中断的实验）
            log_path = OUTPUT_BASE / out_dir / "experiment.log"
            if log_path.exists():
                logger.info(f"实验 {name} 存在日志但未完成，跳过（可能需要手动处理）")
                continue
            return name, out_dir, extra_args
    return None, None, None


def count_running_experiments():
    """统计正在运行的实验数量"""
    count = 0
    for _, out_dir, _ in ABLATION_QUEUE:
        if is_experiment_running(out_dir):
            count += 1
    return count


def main():
    """主循环"""
    logger.info("=" * 60)
    logger.info("消融实验自动启动器已启动")
    logger.info(f"检查间隔: {CHECK_INTERVAL}秒")
    logger.info(f"最小GPU显存要求: {MIN_GPU_FREE_MB}MB")
    logger.info("=" * 60)

    # 显示初始状态
    logger.info("\n当前队列状态:")
    for name, out_dir, state in get_queue_status():
        logger.info(f"  {name:15} [{out_dir:25}] - {state}")

    while True:
        try:
            # 检查是否所有实验都完成
            all_completed = all(
                is_experiment_completed(out_dir)
                for _, out_dir, _ in ABLATION_QUEUE
            )

            if all_completed:
                logger.info("所有消融实验已完成！")
                break

            # 统计运行中的实验
            running_count = count_running_experiments()
            logger.info(f"当前运行中的实验: {running_count}")

            # 如果没有实验在运行，或者GPU显存充足，尝试启动新实验
            gpu_free = get_gpu_free_memory()
            logger.info(f"GPU可用显存: {gpu_free}MB")

            if running_count == 0 or (running_count < 2 and gpu_free > MIN_GPU_FREE_MB):
                name, out_dir, extra_args = find_next_experiment()
                if name:
                    logger.info(f"准备启动下一个实验: {name}")
                    if start_experiment(name, out_dir, extra_args):
                        logger.info(f"实验 {name} 启动成功")
                    else:
                        logger.error(f"实验 {name} 启动失败")
                else:
                    logger.info("没有待启动的实验")

            # 显示当前状态
            logger.info("\n当前队列状态:")
            for name, out_dir, state in get_queue_status():
                logger.info(f"  {name:15} - {state}")

        except KeyboardInterrupt:
            logger.info("\n用户中断，退出...")
            break
        except Exception as e:
            logger.error(f"发生错误: {e}")

        # 等待下一次检查
        logger.info(f"\n等待 {CHECK_INTERVAL} 秒后再次检查...")
        time.sleep(CHECK_INTERVAL)

    logger.info("消融实验自动启动器已退出")


if __name__ == "__main__":
    main()
