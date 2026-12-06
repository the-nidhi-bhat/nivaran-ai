$ErrorActionPreference = "Stop"
param(
    [string]$Source = "nivaran.sqlite3",
    [string]$Destination = "backups\nivaran-$(Get-Date -Format 'yyyyMMdd-HHmmss').sqlite3"
)
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination) | Out-Null
$env:PYTHONPATH = "backend"
py -3.11 -c "from app.db import backup_database; import sys; backup_database(sys.argv[1], sys.argv[2])" $Source $Destination
Write-Host "Created backup: $Destination"
