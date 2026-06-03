$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $repoRoot

Write-Host "== Runner process ==" -ForegroundColor Cyan
$runner = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" |
    Where-Object { $_.CommandLine -like "*reproduce_paper_full_windows.py*" }
if ($runner) {
    $runner | Select-Object ProcessId, ParentProcessId, CommandLine | Format-List
} else {
    Write-Host "No full Windows runner is currently running."
}

Write-Host "== Current child process ==" -ForegroundColor Cyan
$children = Get-CimInstance Win32_Process -Filter "name = 'python.exe'" |
    Where-Object { $runner -and $_.ParentProcessId -eq $runner.ProcessId }
if ($children) {
    $children | Select-Object ProcessId, ParentProcessId, CommandLine | Format-List
} else {
    Write-Host "No Python child process found."
}

Write-Host "== Report summary ==" -ForegroundColor Cyan
if (Test-Path reports\paper_full_windows.csv) {
    Import-Csv reports\paper_full_windows.csv |
        Group-Object status |
        Select-Object Name, Count |
        Format-Table -AutoSize

    Write-Host "== Last results ==" -ForegroundColor Cyan
    Import-Csv reports\paper_full_windows.csv |
        Select-Object -Last 12 dataset, project, status, reached_vuln_method, elapsed_seconds |
        Format-Table -AutoSize
} else {
    Write-Host "reports\paper_full_windows.csv does not exist yet."
}

Write-Host "== Latest runner log ==" -ForegroundColor Cyan
$latest = Get-ChildItem logs -Filter "full_windows_runner_*.out.log" -ErrorAction SilentlyContinue |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 1
if ($latest) {
    Write-Host $latest.FullName
    Get-Content $latest.FullName -Tail 40
} else {
    Write-Host "No runner stdout log found."
}
