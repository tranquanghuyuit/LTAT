param(
    [switch]$Fresh,
    [switch]$IncludeCommonsText,
    [switch]$IncludePrimeVul
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

if ($Fresh -and (Test-Path "logs\validation_results.jsonl")) {
    Remove-Item "logs\validation_results.jsonl" -Force
}

$cases = @(
    @{
        Dataset = "cwe-bench-java"
        DiffDir = "results\faultline_java"
        Project = "zeroturnaround__zt-zip_CVE-2018-1002201_1.12"
    }
)

if ($IncludeCommonsText) {
    $cases += @{
        Dataset = "cwe-bench-java"
        DiffDir = "results\faultline_java"
        Project = "asf__commons-text_CVE-2022-42889_1.9"
    }
}

if ($IncludePrimeVul) {
    $cases += @{
        Dataset = "primevul"
        DiffDir = "results\faultline_primevul"
        Project = "radvd_CVE-2011-3602"
    }
}

foreach ($case in $cases) {
    Write-Host "== Recreate official artifact: $($case.Dataset) / $($case.Project) ==" -ForegroundColor Cyan
    python scripts\recreate_workdir.py `
        --dataset $case.Dataset `
        --diffdir $case.DiffDir `
        --filter $case.Project `
        --overwrite

    Write-Host "== Evaluate official artifact: $($case.Dataset) / $($case.Project) ==" -ForegroundColor Cyan
    python evaluate.py `
        --dataset $case.Dataset `
        --filter $case.Project
}

python scripts\summarize_validation_results.py
