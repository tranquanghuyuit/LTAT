param(
    [ValidateSet("all", "cwe-bench-java", "primevul")]
    [string]$Dataset = "all",
    [string[]]$Filter,
    [int]$Limit = 0,
    [switch]$PaperMode,
    [int]$PrimeVulLimit = 0,
    [switch]$Fresh,
    [switch]$Resume,
    [string[]]$RetryStatuses,
    [int]$RecreateTimeout = 900,
    [int]$EvaluateTimeout = 1800
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

$argsList = @(
    "scripts\reproduce_paper_full_windows.py",
    "--dataset", $Dataset,
    "--recreate-timeout", "$RecreateTimeout",
    "--evaluate-timeout", "$EvaluateTimeout"
)

if ($Fresh) {
    $argsList += "--fresh"
}

if ($PaperMode) {
    $argsList += "--paper-mode"
}

if ($PrimeVulLimit -gt 0) {
    $argsList += @("--primevul-limit", "$PrimeVulLimit")
}

if ($Resume) {
    $argsList += "--resume"
}

if ($RetryStatuses -and $RetryStatuses.Count -gt 0) {
    $argsList += "--retry-statuses"
    $argsList += $RetryStatuses
}

if ($Limit -gt 0) {
    $argsList += @("--limit", "$Limit")
}

if ($Filter -and $Filter.Count -gt 0) {
    $argsList += "--filter"
    $argsList += $Filter
}

python -u @argsList
