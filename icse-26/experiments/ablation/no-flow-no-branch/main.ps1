$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
Set-Location $repoRoot
python experiments\ablation\_shared\ablation_tool.py run --variant no-flow-no-branch
Write-Host ""
Write-Host "Outputs are in experiments\ablation\results"
