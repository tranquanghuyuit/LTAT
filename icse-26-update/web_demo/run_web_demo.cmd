@echo off
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set FAULTLINE_WEB_PORT=8766
python -u web_demo\server.py
endlocal
