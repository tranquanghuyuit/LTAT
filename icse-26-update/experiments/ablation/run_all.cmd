@echo off
setlocal
cd /d "%~dp0..\.."
python experiments\ablation\_shared\ablation_tool.py run --variant full
python experiments\ablation\_shared\ablation_tool.py run --variant no-flow
python experiments\ablation\_shared\ablation_tool.py run --variant no-branch
python experiments\ablation\_shared\ablation_tool.py run --variant no-flow-no-branch
python experiments\ablation\_shared\ablation_tool.py summarize
echo.
echo Outputs are in experiments\ablation\results
pause
