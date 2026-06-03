$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo

python main.py --dataset demo-java --project demo-path-traversal --model demo-replay --verbose
