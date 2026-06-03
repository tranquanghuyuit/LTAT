param(
    [ValidateSet("full", "no-flow", "no-branch", "no-flow-no-branch")]
    [string]$Variant = "full",
    [string]$Dataset = "demo-java",
    [string]$Project = "demo-path-traversal",
    [string]$Model = "demo-replay",
    [double]$Budget = 2.0,
    [int]$Timeout = 900,
    [switch]$UsePatch,
    [switch]$ReplayLatest
)

$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $repoRoot

$argsList = @(
    "scripts\run_case_detailed.py",
    "--dataset", $Dataset,
    "--project", $Project,
    "--variant", $Variant,
    "--model", $Model,
    "--budget", "$Budget",
    "--timeout", "$Timeout"
)

if ($UsePatch) {
    $argsList += "--use-patch"
}

if ($ReplayLatest) {
    $argsList += "--replay-latest"
}

python @argsList
