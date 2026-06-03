param(
    [string]$Model = "freemodel-openai",
    [double]$Budget = 5.0,
    [int]$Timeout = 2400,
    [switch]$Ablation,
    [switch]$IncludePrimeVul
)

$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

function Remove-ProjectWorkdir {
    param(
        [string]$Dataset,
        [string]$Project,
        [string]$Variant
    )

    $suffix = ""
    if ($Variant -eq "no_flow") { $suffix = "_no_flow" }
    if ($Variant -eq "no_branch") { $suffix = "_no_branch" }
    if ($Variant -eq "no_flow_no_branch") { $suffix = "_no_flow_no_branch" }

    $projectRoot = Join-Path $repoRoot "data\$Dataset\workdir$suffix\project-sources"
    $target = Join-Path $projectRoot $Project
    if (-not (Test-Path $target)) {
        return
    }

    $resolvedRoot = (Resolve-Path $projectRoot).Path
    $resolvedTarget = (Resolve-Path $target).Path
    if (-not $resolvedTarget.StartsWith($resolvedRoot)) {
        throw "Refusing to remove unexpected path: $resolvedTarget"
    }
    [System.IO.Directory]::Delete("\\?\" + $resolvedTarget, $true)
}

$cases = @(
    @{ Dataset = "cwe-bench-java"; Project = "zeroturnaround__zt-zip_CVE-2018-1002201_1.12"; Note = "CWE-22 path traversal" },
    @{ Dataset = "cwe-bench-java"; Project = "asf__commons-text_CVE-2022-42889_1.9"; Note = "CWE-94 code injection" }
)

if ($IncludePrimeVul) {
    $cases += @{ Dataset = "primevul"; Project = "radvd_CVE-2011-3602"; Note = "PrimeVul CWE-22 path traversal" }
}

$variants = @(
    @{ Name = "full"; Args = @() }
)
if ($Ablation) {
    $variants += @{ Name = "no_flow"; Args = @("--no_flow") }
    $variants += @{ Name = "no_branch"; Args = @("--no_branch") }
    $variants += @{ Name = "no_flow_no_branch"; Args = @("--no_flow", "--no_branch") }
}

foreach ($case in $cases) {
    foreach ($variant in $variants) {
        Write-Host "== Running $($case.Dataset) / $($case.Project) / $($variant.Name) ==" -ForegroundColor Cyan
        Remove-ProjectWorkdir -Dataset $case.Dataset -Project $case.Project -Variant $variant.Name
        $args = @(
            "main.py",
            "--dataset", $case.Dataset,
            "--project", $case.Project,
            "--model", $Model,
            "--budget", "$Budget",
            "--timeout", "$Timeout",
            "--verbose"
        ) + $variant.Args
        python @args
    }
}

python scripts\summarize_faultline_results.py
