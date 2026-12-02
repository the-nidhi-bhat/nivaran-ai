param(
  [int]$BackendPort = 8000,
  [int]$FrontendPort = 3000
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$py = "C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe"
if (-not (Test-Path $py)) { throw "Python 3.11 not found at $py" }

$env:PYTHONPATH = "backend"
if (-not $env:NIVARAN_DEMO_ADMIN_KEY) { $env:NIVARAN_DEMO_ADMIN_KEY = "test-key-not-for-production" }
$env:NEXT_PUBLIC_NIVARAN_API_BASE = "http://127.0.0.1:$BackendPort"

Write-Host "Starting backend on http://127.0.0.1:$BackendPort"
Start-Process -FilePath $py -ArgumentList "-m","uvicorn","app.main:app","--host","127.0.0.1","--port","$BackendPort" -WorkingDirectory $root

Write-Host "Starting frontend on http://127.0.0.1:$FrontendPort"
Start-Process -FilePath "npm.cmd" -ArgumentList "run","dev","--","--port","$FrontendPort" -WorkingDirectory (Join-Path $root "frontend")

Write-Host "Backend:  http://127.0.0.1:$BackendPort"
Write-Host "Frontend: http://127.0.0.1:$FrontendPort"
