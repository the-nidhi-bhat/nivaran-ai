param(
    [Parameter(Mandatory=$true)][string]$Backup,
    [string]$Destination = "data/nivaran-dev.sqlite3"
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv/Scripts/python.exe"
$parent = Split-Path -Parent $Destination
if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
$previous = $env:PYTHONPATH
try {
    $env:PYTHONPATH = Join-Path $root "backend"
    & $python -c "from app.db import restore_database; import sys; restore_database(sys.argv[1], sys.argv[2])" $Backup $Destination
    if ($LASTEXITCODE -ne 0) { throw "Database operation failed" }
} finally {
    $env:PYTHONPATH = $previous
}
Write-Host "Restored backup: $Destination"
