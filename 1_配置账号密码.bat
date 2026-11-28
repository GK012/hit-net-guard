@echo off
chcp 65001 >nul
cd /d "%~dp0"
python hit_net_guard.py --setup
echo.
pause
