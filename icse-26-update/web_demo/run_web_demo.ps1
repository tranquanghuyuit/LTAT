$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

$env:PYTHONIOENCODING = "utf-8"
$env:FAULTLINE_WEB_PORT = "8766"
python -u web_demo\server.py
