$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $repoRoot

python scripts\make_paper100_cwe_breakdown.py
python scripts\make_paper_flow_figure.py --input reports\paper_full_windows.csv --primevul-limit 30 --out-dir reports\visuals
python scripts\make_reproduction_visuals.py --input reports\paper_full_windows.csv --out-dir reports\visuals
python scripts\make_manual_inspection_report.py
python scripts\make_paper_completion_report.py

Write-Host ""
Write-Host "Regenerated paper reports."
