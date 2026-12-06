$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$geo = Join-Path $env:USERPROFILE "OneDrive\Desktop\projects main\nivaran-ai-v4-preparation\data\handoff\nivaran_geographic_handoff_v2.db"
if (-not (Test-Path $geo)) {
    throw "Frozen V2 geographic database not found at $geo"
}
$hash = (Get-FileHash -LiteralPath $geo -Algorithm SHA256).Hash
$expected = "C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E"
if ($hash -ne $expected) {
    throw "Frozen V2 geographic database checksum mismatch"
}

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    py -3.11 -m venv .venv
}
& ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt

$env:NATIONAL_DB_PATH = $geo
$env:NIVARAN_DB_PATH = "qa-nivaran.sqlite3"
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = "synthetic-bootstrap-token-at-least-32-char-2026"
$env:NIVARAN_CORS_ORIGINS = "http://127.0.0.1:5174,http://localhost:5174"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"

Start-Process -FilePath ".venv\Scripts\python.exe" -ArgumentList "-m","uvicorn","app.main:app","--app-dir","backend","--host","127.0.0.1","--port","8001"
Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev","--prefix","qa-frontend"

Write-Host "Backend: http://127.0.0.1:8001"
Write-Host "Swagger: http://127.0.0.1:8001/docs"
Write-Host "QA frontend: http://127.0.0.1:5174"
