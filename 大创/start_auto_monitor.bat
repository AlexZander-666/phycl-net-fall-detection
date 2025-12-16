@echo off
REM 自动训练监控脚本启动器
REM Auto Training Monitor Launcher

echo ================================================================================
echo 自动训练监控脚本 (Auto Training Monitor)
echo ================================================================================
echo.
echo 此脚本将监控当前训练进度，当 ResNet/LSTM/AMSNetV2/TCN 任意一个完成后
echo 自动启动 Transformer 和 InceptionTime 训练
echo.
echo This script monitors current training and auto-starts Transformer and
echo InceptionTime when any of ResNet/LSTM/AMSNetV2/TCN completes.
echo.
echo ================================================================================
echo.

REM 激活虚拟环境（如果有的话）
if exist venv\Scripts\activate.bat (
    echo Activating virtual environment...
    call venv\Scripts\activate.bat
)

REM 启动监控脚本
echo Starting monitor script...
python auto_train_next.py

echo.
echo ================================================================================
echo 监控脚本已退出 (Monitor script exited)
echo ================================================================================
pause
