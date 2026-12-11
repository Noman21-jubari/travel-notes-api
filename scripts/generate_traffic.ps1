<#
.SYNOPSIS
  Generate normal and error traffic for the Travel Notes API demo.
.EXAMPLE
  .\scripts\generate_traffic.ps1 -DurationSeconds 120
#>
param(
    [string]$BaseUrl = "http://localhost:5000",
    [int]$DurationSeconds = 120,
    [int]$ErrorEvery = 2    # call /simulate-error every Nth round
)

$ProgressPreference = "SilentlyContinue"   # hide the slow progress bar of Invoke-WebRequest
$cities = @("Istanbul", "Ankara", "Izmir", "Antalya", "Bursa")
$counts = @{}

function Send-Request {
    param([string]$Method, [string]$Path, [string]$Body)
    # DisableKeepAlive: a new connection per request. With a reused connection, Windows PowerShell 5.1
    # delayed the POST body by ~40 ms, which showed up as fake API latency in Grafana (p95).
    $params = @{ Uri = "$BaseUrl$Path"; Method = $Method; UseBasicParsing = $true; TimeoutSec = 5; DisableKeepAlive = $true }
    if ($Body) { $params.Body = $Body; $params.ContentType = "application/json" }
    try {
        $status = [string](Invoke-WebRequest @params).StatusCode
    } catch {
        # 4xx/5xx responses throw an exception in PowerShell 5.1; read the status code from it
        if ($_.Exception.Response) { $status = [string][int]$_.Exception.Response.StatusCode }
        else { $status = "no-response" }
    }
    $script:counts[$status] = 1 + [int]$script:counts[$status]
}

Write-Host "Sending traffic to $BaseUrl for $DurationSeconds seconds..."
$end = (Get-Date).AddSeconds($DurationSeconds)
$round = 0
while ((Get-Date) -lt $end) {
    $round++
    $city = $cities[$round % $cities.Count]

    # Normal requests -> INFO logs, 2xx
    Send-Request "GET"  "/notes"
    Send-Request "POST" "/notes" (@{ city = $city; note = "Demo note $round" } | ConvertTo-Json -Compress)
    Send-Request "GET"  "/notes/1"

    # Client errors -> WARNING logs, 400 and 404
    if ($round % 3 -eq 0) {
        Send-Request "POST" "/notes" (@{ city = $city } | ConvertTo-Json -Compress)
        Send-Request "GET"  "/notes/99999"
    }

    # Server error -> ERROR log, 500
    if ($round % $ErrorEvery -eq 0) {
        Send-Request "GET" "/simulate-error"
    }

    Start-Sleep -Milliseconds 500
}

Write-Host "Done after $round rounds. Responses by status code:"
$counts.GetEnumerator() | Sort-Object Name | ForEach-Object { "  {0}: {1}" -f $_.Name, $_.Value }
