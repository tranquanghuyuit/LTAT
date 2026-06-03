@echo off
setlocal
cd /d "%~dp0..\..\.."
python experiments\ablation\_shared\ablation_tool.py run --variant no-flow-no-branch
echo.
echo Outputs are in experiments\ablation\results
pause
