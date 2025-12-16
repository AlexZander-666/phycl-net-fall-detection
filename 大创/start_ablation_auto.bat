@echo off
chcp 65001 >nul
title 消融实验自动启动器

echo ============================================
echo    消融实验自动启动器
echo ============================================
echo.
echo 功能:
echo   - 监控当前运行的消融实验
echo   - 当一个实验完成时自动启动下一个
echo   - 自动检查GPU显存避免OOM
echo.
echo 按 Ctrl+C 可随时停止监控
echo ============================================
echo.

cd /d "%~dp0"
python ablation_auto_launcher.py

echo.
echo 自动启动器已退出
pause
