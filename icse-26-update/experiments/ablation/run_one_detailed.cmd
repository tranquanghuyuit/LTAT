@echo off
setlocal
cd /d "%~dp0..\.."
powershell -ExecutionPolicy Bypass -File experiments\ablation\run_one_detailed.ps1 %*
pause
