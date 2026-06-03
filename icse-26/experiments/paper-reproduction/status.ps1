$ErrorActionPreference = "Stop"
$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $repoRoot

Write-Host "== Paper-count 100 =="
if (Test-Path reports\paper100\paper100_results.csv) {
    Import-Csv reports\paper100\paper100_results.csv |
        Group-Object dataset |
        Select-Object Name, Count |
        Format-Table -AutoSize

    Import-Csv reports\paper100\paper100_results.csv |
        Group-Object dataset, status |
        Sort-Object Name |
        Select-Object Name, Count |
        Format-Table -AutoSize
} else {
    Write-Host "reports\paper100\paper100_results.csv does not exist yet."
}

Write-Host "== Ablation =="
if (Test-Path experiments\ablation\results\ablation_aggregate.csv) {
    Import-Csv experiments\ablation\results\ablation_aggregate.csv |
        Select-Object variant_label, cases, success, failed, success_rate, wall_seconds |
        Format-Table -AutoSize
} else {
    Write-Host "experiments\ablation\results\ablation_aggregate.csv does not exist yet."
}

Write-Host "== Main report files =="
@(
    "reports\paper100\paper100_report.md",
    "reports\paper100\paper100_cwe_success.svg",
    "reports\visuals\paper_count_100_flow.svg",
    "reports\visuals\paper_full_windows_dashboard.html",
    "reports\manual_inspection\manual_inspection.md",
    "reports\paper_completion_report.md",
    "experiments\ablation\results\ablation_comparison.md"
) | ForEach-Object {
    [pscustomobject]@{ Path = $_; Exists = Test-Path $_ }
} | Format-Table -AutoSize
