@echo off
setlocal
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
python -u web_demo\server.py
endlocal
