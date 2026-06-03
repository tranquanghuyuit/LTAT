@echo off
setlocal
cd /d "%~dp0..\.."
python scripts\batch_run_faultline.py ^
  --dataset cwe-bench-java ^
  --methods update ^
  --variants no-flow-no-branch ^
  --model freemodel-openai ^
  --budget 5 ^
  --agent-timeout 2400 ^
  --run-timeout 3600 ^
  --top-k 3 ^
  --require-coverage ^
  --cases-file experiments\batch\recommended_cwe22_fast_cases.txt ^
  --only-build-success ^
  --limit 8 ^
  --resume success ^
  --echo
python scripts\summarize_batch_results.py
pause
