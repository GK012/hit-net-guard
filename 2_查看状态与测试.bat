@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 当前网络与校园网状态 ===
python hit_net_guard.py --status
echo.
echo === 执行一次巡检（如离线则自动重连） ===
python hit_net_guard.py --verbose
echo.
pause
