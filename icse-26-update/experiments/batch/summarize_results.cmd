@echo off
setlocal
cd /d "%~dp0..\.."
python scripts\summarize_batch_results.py
pause
