# Run from the project root in Windows PowerShell. No account changes or seeding.
param([switch]$National,[switch]$LocalDemo,[switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$env:NEXT_TELEMETRY_DISABLED='1'
$env:DO_NOT_TRACK='1'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$web = Join-Path $root 'frontend'
$python = Join-Path $root '.venv/Scripts/python.exe'
$env:NIVARAN_DB_PATH = (Resolve-Path (Join-Path $root 'data/rc-dec15.sqlite3')).Path
$env:NIVARAN_PRIVATE_EVIDENCE_DIR = Join-Path $root '.acceptance-private/rc-evidence'
if ($National) {
    $reference=Join-Path $root '../nivaran-ai-v4-preparation/data/handoff/nivaran_geographic_handoff_v2.db'
    if ((Get-FileHash -LiteralPath $reference -Algorithm SHA256).Hash -ne 'c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e') {
        throw 'The geographic handoff does not match the approved snapshot.'
    }
    $env:NATIONAL_DB_PATH=(Resolve-Path -LiteralPath $reference).Path
} else { $env:NATIONAL_DB_PATH = $null }
$logs=Join-Path $root 'reports/acceptance-run'
New-Item -ItemType Directory -Force $logs | Out-Null
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = $null
$env:PYTHONPATH = Join-Path $root 'backend'
$env:NIVARAN_LLM_PROVIDER = 'none'
$env:NIVARAN_USE_E5 = '0'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:NIVARAN_CORS_ORIGINS = 'http://127.0.0.1:3320,http://localhost:3320'
$env:NEXT_PUBLIC_NIVARAN_API_BASE = 'http://127.0.0.1:8320'
$url = 'http://127.0.0.1:3320/'
foreach ($port in 3320,8320) {
    $probe = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,$port)
    try { $probe.Start() } finally { $probe.Stop() }
}
function Wait-ReviewPage($address) {
    foreach ($attempt in 1..90) {
        if ($api.HasExited -or $ui.HasExited) { throw 'A server exited. Inspect review logs under reports/acceptance-run.' }
        try {
            if ((Invoke-WebRequest -UseBasicParsing -Uri $address -TimeoutSec 10).StatusCode -eq 200) { return }
        } catch { Start-Sleep 1 }
    }
    throw "No response from $address"
}
$entry='app.main:app'
$env:NIVARAN_LOCAL_DEMO=$null
$env:NIVARAN_REVIEW_KEY=$null
if ($LocalDemo) {
    if ($env:NODE_ENV -eq 'production') { throw 'Local review disabled in production.' }
    $env:NODE_ENV='development'
    $env:NIVARAN_LOCAL_DEMO='1'
    $env:NIVARAN_REVIEW_KEY=[guid]::NewGuid().ToString('N')+[guid]::NewGuid().ToString('N')
    $entry='scripts.local_review:app'
}
$env:LANGFUSE_PUBLIC_KEY=$null
$env:LANGFUSE_SECRET_KEY=$null
$env:NIVARAN_OTLP_ENDPOINT=$null
$api=$null
$ui=$null
try {
    $api=Start-Process -PassThru -WindowStyle Hidden -WorkingDirectory $root -FilePath $python -ArgumentList "-m uvicorn $entry --host 127.0.0.1 --port 8320 --no-proxy-headers --no-access-log" -RedirectStandardError "$logs/review-api.log"
    $ui=Start-Process -PassThru -WindowStyle Hidden -WorkingDirectory $web -FilePath node.exe -ArgumentList 'node_modules/next/dist/bin/next dev -H 127.0.0.1 -p 3320' -RedirectStandardError "$logs/review-web.log" -RedirectStandardOutput "$logs/review-next.log"
    Wait-ReviewPage 'http://127.0.0.1:8320/health'
    if ($National -and (Invoke-RestMethod 'http://127.0.0.1:8320/health').geography.scope -ne 'operator_supplied') {
        throw 'Operator geography was not loaded.'
    }
    Wait-ReviewPage $url
    Write-Host "NIVARAN AI ready at $url. Keep this terminal open. Press Ctrl+C to stop."
    $brave = @(
        "$env:ProgramFiles\BraveSoftware\Brave-Browser\Application\brave.exe"
        "${env:ProgramFiles(x86)}\BraveSoftware\Brave-Browser\Application\brave.exe"
        "$env:USERPROFILE\AppData\Local\BraveSoftware\Brave-Browser\Application\brave.exe"
    ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($NoBrowser) { Write-Host "Headless review ready." } elseif ($brave) {
        try { Start-Process -FilePath $brave -ArgumentList $url -WindowStyle Normal }
        catch { Write-Warning "Open $url in Brave. The servers are still running." }
    } else { Write-Warning "Brave not found. Open $url in Brave manually." }
    while (!$api.HasExited -and !$ui.HasExited) { Start-Sleep 5 }
} finally {
    foreach ($server in $api,$ui) {
        if ($server -and !$server.HasExited) { taskkill.exe /PID $server.Id /T /F | Out-Null }
    }
}
