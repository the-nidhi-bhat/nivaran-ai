$ErrorActionPreference = "Stop"
param(
    [Parameter(Mandatory=$true)][string]$Backup,
    [string]$Destination = "nivaran.sqlite3"
)
$env:PYTHONPATH = "backend"
py -3.11 -c "from app.db import restore_database; import sys; restore_database(sys.argv[1], sys.argv[2])" $Backup $Destination
Write-Host "Restored backup: $Destination"
