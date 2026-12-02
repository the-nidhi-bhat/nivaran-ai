param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 3000,
  [string]$DbPath = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = "C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

if (-not $DbPath) { $DbPath = Join-Path $root "data\nivaran-dev.sqlite3" }
$dbDir = Split-Path -Parent $DbPath
if (-not (Test-Path $dbDir)) { New-Item -ItemType Directory -Path $dbDir -Force | Out-Null }

$frontendOrigin = "http://localhost:$FrontendPort"
$frontendOrigin127 = "http://127.0.0.1:$FrontendPort"
$env:PYTHONPATH = "backend"
$env:NIVARAN_DB_PATH = $DbPath
if (-not $env:NIVARAN_DEMO_ADMIN_KEY) { $env:NIVARAN_DEMO_ADMIN_KEY = "test-key-not-for-production" }
$env:NIVARAN_CORS_ORIGINS = "$frontendOrigin,$frontendOrigin127,http://localhost:3000,http://127.0.0.1:3000"
$env:NEXT_PUBLIC_NIVARAN_API_BASE = "http://127.0.0.1:$BackendPort"

Write-Host "Starting backend on http://127.0.0.1:$BackendPort (DB: $DbPath)"
Start-Process -FilePath $py -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","$BackendPort" -WorkingDirectory $root

Write-Host "Starting frontend on $frontendOrigin"
Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev","--","--port","$FrontendPort" -WorkingDirectory (Join-Path $root "frontend")

Write-Host "Backend:  http://127.0.0.1:$BackendPort"
Write-Host "Frontend: $frontendOrigin"
Write-Host "CORS:     $env:NIVARAN_CORS_ORIGINS"
