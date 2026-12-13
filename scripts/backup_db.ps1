param(
    [string]$Source = "data/nivaran-dev.sqlite3",
    [string]$Destination = "backups\nivaran-$(Get-Date -Format 'yyyyMMdd-HHmmss').sqlite3"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv/Scripts/python.exe"
$parent = Split-Path -Parent $Destination
if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
$previous = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $root "backend"
    & $python -c "from app.db import backup_database; import sys; backup_database(sys.argv[1], sys.argv[2])" $Source $Destination
    if ($LASTEXITCODE -ne 0) { throw "Database operation failed" }
} finally {
    $env:PYTHONPATH = $previous
}
Write-Host "Created backup: $Destination"
