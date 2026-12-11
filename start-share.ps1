# Smart Attendance System - one-command public share (app + Cloudflare tunnel)
# Usage:
#   .\start-share.ps1            start app (if needed) + tunnel, print public URL
#   .\start-share.ps1 -Status    show app/tunnel/URL status only
#   .\start-share.ps1 -Stop      stop the tunnel (app keeps running)
#
# IMPORTANT LESSON (Error 1033 root cause): Start-Process REFUSES to redirect
# stdout and stderr to the SAME file, so never do:
#   -RedirectStandardOutput $log -RedirectStandardError $log   <- process never starts!
# Always use two different log files (tunnel-out.log / tunnel-err.log below).
param([switch]$Stop, [switch]$Status)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
Set-Location $root
$appUrl = 'http://127.0.0.1:5000'
$urlFile = Join-Path $root 'current-url.txt'
$cfExe = Join-Path $root 'cloudflared.exe'
$cfOut = Join-Path $root 'tunnel-out.log'
$cfErr = Join-Path $root 'tunnel-err.log'

function Get-TunnelUrl {
    if (-not (Test-Path $cfErr)) { return $null }
    $raw = Get-Content $cfErr -Raw -ErrorAction SilentlyContinue
    if ($raw -match 'https://[a-z0-9-]+\.trycloudflare\.com') { return $Matches[0] }
    return $null
}

function Test-Health([string]$url) {
    try {
        $r = Invoke-WebRequest -UseBasicParsing -Uri "$url/health" -TimeoutSec 8 -ErrorAction Stop
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Get-CurrentUrl {
    $u = Get-TunnelUrl
    if (-not $u -and (Test-Path $urlFile)) { $u = (Get-Content $urlFile -Raw).Trim() }
    return $u
}

if ($Stop) {
    $p = Get-Process cloudflared -ErrorAction SilentlyContinue
    if ($p) { $p | Stop-Process -Force; Write-Host 'Tunnel stopped. The public URL is now dead (expected).' }
    else { Write-Host 'No cloudflared process running.' }
    return
}

if ($Status) {
    Write-Host "Local app ($appUrl/health): $(Test-Health $appUrl)"
    $cf = Get-CurrentUrl
    $tunnelRunning = [bool](Get-Process cloudflared -ErrorAction SilentlyContinue)
    Write-Host "Tunnel process running      : $tunnelRunning"
    Write-Host "Public URL                  : $cf"
    if ($cf) { Write-Host "Public URL reachable        : $(Test-Health $cf)" }
    return
}

# 1) Make sure the Flask app is up; start it hidden if it is not.
if (-not (Test-Health $appUrl)) {
    Write-Host 'App not responding - starting it (logs: server-out.log / server-err.log)...'
    $py = Join-Path $root 'venv\Scripts\python.exe'
    if (-not (Test-Path $py)) { $py = 'python' }
    Start-Process $py -ArgumentList 'app\main.py' -WorkingDirectory $root `
        -RedirectStandardOutput (Join-Path $root 'server-out.log') `
        -RedirectStandardError  (Join-Path $root 'server-err.log') `
        -WindowStyle Hidden | Out-Null
    for ($i = 0; $i -lt 30 -and -not (Test-Health $appUrl); $i++) { Start-Sleep -Seconds 1 }
    if (-not (Test-Health $appUrl)) {
        Write-Host 'ERROR: app did not come up. Last server errors:' -ForegroundColor Red
        Get-Content (Join-Path $root 'server-err.log') -Tail 20 -ErrorAction SilentlyContinue
        return
    }
}
Write-Host 'Local app is healthy.'

# 2) Reuse a live tunnel if its URL still works; otherwise (re)start it.
$existing = Get-Process cloudflared -ErrorAction SilentlyContinue
$url = Get-TunnelUrl
if ($existing -and $url -and (Test-Health $url)) {
    Write-Host 'Existing tunnel is alive - reusing it.'
} else {
    if ($existing) { $existing | Stop-Process -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 1 }
    if (-not (Test-Path $cfExe)) { Write-Host "ERROR: $cfExe not found." -ForegroundColor Red; return }
    Remove-Item $cfOut, $cfErr -Force -ErrorAction SilentlyContinue
    Write-Host 'Starting Cloudflare tunnel in the background...'
    $proc = Start-Process $cfExe -ArgumentList 'tunnel','--url',$appUrl,'--no-autoupdate' `
        -WorkingDirectory $root -RedirectStandardOutput $cfOut -RedirectStandardError $cfErr `
        -WindowStyle Hidden -PassThru
    $url = $null
    for ($i = 0; $i -lt 30 -and -not $url; $i++) {
        Start-Sleep -Seconds 1
        if ($proc.HasExited) { break }
        $url = Get-TunnelUrl
    }
    if (-not $url) {
        Write-Host 'ERROR: tunnel did not produce a URL. Last tunnel errors:' -ForegroundColor Red
        Get-Content $cfErr -Tail 25 -ErrorAction SilentlyContinue
        return
    }
}

# 3) Wait until the public URL really answers from the internet, then publish it.
for ($i = 0; $i -lt 20 -and -not (Test-Health $url); $i++) { Start-Sleep -Seconds 1 }
if (-not (Test-Health $url)) {
    Write-Host "ERROR: tunnel URL $url does not answer yet - see tunnel-err.log" -ForegroundColor Red
    return
}
Set-Content -Path $urlFile -Value $url -Encoding ASCII
try { Set-Clipboard -Value $url } catch { }

Write-Host ''
Write-Host '============================================================' -ForegroundColor Green
Write-Host '  PUBLIC URL (already copied to clipboard - just paste & send):'
Write-Host "  $url"
Write-Host '  Demo login: student@university.edu / student123'
Write-Host '  Keep this PC ON and awake while your friend uses it.'
Write-Host '  To stop:  .\start-share.ps1 -Stop'
Write-Host '============================================================' -ForegroundColor Green
