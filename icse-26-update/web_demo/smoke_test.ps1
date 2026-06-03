$ErrorActionPreference = "Stop"

$repoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$port = 8766
$baseUrl = "http://127.0.0.1:$port"
Set-Location $repoRoot

function Ensure-Server {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    if ($conn) {
        Write-Host "[OK] Web server already listening on $baseUrl"
        return
    }

    $out = Join-Path $repoRoot "web_demo\server.out.log"
    $err = Join-Path $repoRoot "web_demo\server.err.log"
    Start-Process -FilePath python `
        -ArgumentList @("-u", "web_demo\server.py") `
        -WorkingDirectory $repoRoot `
        -RedirectStandardOutput $out `
        -RedirectStandardError $err `
        -WindowStyle Hidden | Out-Null
    Start-Sleep -Seconds 2
    Invoke-WebRequest -Uri "$baseUrl/api/summary" -UseBasicParsing -TimeoutSec 10 | Out-Null
    Write-Host "[OK] Web server started on $baseUrl"
}

function Run-WebJob {
    param(
        [hashtable]$Payload,
        [int]$TimeoutSec = 1200
    )

    $body = $Payload | ConvertTo-Json -Depth 6
    $start = Invoke-RestMethod -Uri "$baseUrl/api/run" `
        -Method Post `
        -ContentType "application/json" `
        -Body $body `
        -TimeoutSec 20

    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    do {
        Start-Sleep -Milliseconds 500
        $status = Invoke-RestMethod -Uri "$baseUrl/api/jobs/$($start.job_id)" -TimeoutSec 10
        if ($status.finished) {
            return [pscustomobject]@{
                job = $start.job_id
                exit = $status.exit_code
                lines = $status.line_count
                command = ($start.command -join " ")
            }
        }
    } while ((Get-Date) -lt $deadline)

    return [pscustomobject]@{
        job = $start.job_id
        exit = "timeout"
        lines = $status.line_count
        command = ($start.command -join " ")
    }
}

function Assert-JobOk {
    param(
        [string]$Name,
        [object]$Result
    )
    if ($Result.exit -ne 0) {
        throw "$Name failed: exit=$($Result.exit), lines=$($Result.lines)"
    }
    Write-Host "[OK] $Name exit=$($Result.exit) lines=$($Result.lines)"
}

Ensure-Server

$homePage = Invoke-WebRequest -Uri "$baseUrl/" -UseBasicParsing -TimeoutSec 10
if ($homePage.Content -notmatch "FaultLine Update Console") {
    throw "Home page did not load the expected UI."
}
Write-Host "[OK] Home page"

$cases = Invoke-RestMethod -Uri "$baseUrl/api/cases" -TimeoutSec 20
if ($cases.cases.Count -lt 1) {
    throw "No cases returned by /api/cases."
}
Write-Host "[OK] Cases loaded: $($cases.cases.Count)"

$summary = Invoke-RestMethod -Uri "$baseUrl/api/summary" -TimeoutSec 20
if ($summary.paper100.rows -ne 100) {
    throw "Expected paper100 rows to be 100, got $($summary.paper100.rows)."
}
Write-Host "[OK] Paper100 summary rows: $($summary.paper100.rows)"

foreach ($variant in @("full", "no-flow", "no-branch", "no-flow-no-branch")) {
    $payload = @{
        action = "replay-agent"
        variant = $variant
        dataset = "demo-java"
        project = "demo-path-traversal"
        model = "demo-replay"
        budget = 2
        timeout = 900
        use_patch = $false
    }
    Assert-JobOk "Replay $variant" (Run-WebJob $payload 60)
}

foreach ($variant in @("full", "no-flow", "no-branch", "no-flow-no-branch")) {
    $payload = @{
        action = "live-agent"
        variant = $variant
        dataset = "demo-java"
        project = "demo-path-traversal"
        model = "demo-replay"
        budget = 2
        timeout = 900
        use_patch = $false
    }
    Assert-JobOk "Live $variant" (Run-WebJob $payload 1200)
}

foreach ($project in @(
    "zeroturnaround__zt-zip_CVE-2018-1002201_1.12",
    "codehaus-plexus__plexus-archiver_CVE-2018-1002200_3.5"
)) {
    $payload = @{
        action = "coverage-replay"
        variant = "full"
        dataset = "cwe-bench-java"
        project = $project
        model = "demo-replay"
        budget = 2
        timeout = 900
        use_patch = $false
    }
    Assert-JobOk "Coverage $project" (Run-WebJob $payload 90)
}

Write-Host "[OK] Web demo smoke test passed."
