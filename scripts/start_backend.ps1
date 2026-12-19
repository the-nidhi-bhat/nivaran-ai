[CmdletBinding()]
param(
    [ValidateRange(1024,65535)][int]$Port = 8001,
    [ValidateSet('none','sparse')][string]$Provider = 'none',
    [string]$DbPath,
    [switch]$Install,
    [switch]$Check
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if ($Install) {
    if (-not (Test-Path -LiteralPath $python)) {
        py -3.11 -m venv (Join-Path $root '.venv')
        if ($LASTEXITCODE) { throw 'Environment creation failed.' }
    }
    & $python -m pip install -r (Join-Path $root 'backend\requirements.txt')
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
}
if (-not (Test-Path -LiteralPath $python)) { throw 'Use -Install once for initial setup.' }
if (-not $DbPath) { $DbPath = $env:NIVARAN_DB_PATH }
if (-not $DbPath) { $DbPath = Join-Path $root 'nivarandemo.sqlite3' }
$values = @{
    PYTHONPATH = (Join-Path $root 'backend')
    NIVARAN_DB_PATH = [IO.Path]::GetFullPath($DbPath)
    NIVARAN_LLM_PROVIDER = $Provider
    NIVARAN_USE_E5 = '0'
    HF_HUB_OFFLINE = '1'
    TRANSFORMERS_OFFLINE = '1'
    LANGFUSE_PUBLIC_KEY = ''
    LANGFUSE_SECRET_KEY = ''
    NIVARAN_OTLP_ENDPOINT = ''
}
$original = @{}
try {
    foreach ($key in $values.Keys) {
        $original[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
        [Environment]::SetEnvironmentVariable($key,$values[$key],'Process')
    }
    if ($Check) {
        & $python -m pip check
        if ($LASTEXITCODE) { throw 'Python dependency check failed.' }
        @'
from app.main import app
from fastapi.testclient import TestClient
with TestClient(app) as client:
    response = client.get("/health")
    response.raise_for_status()
    data = response.json()
    print(data["ok"], data["geography"]["mode"], data["capabilities"]["advisory"])
    if not data["ok"] or data["geography"]["connection_status"] != "connected":
        raise SystemExit(1)
'@ | & $python -
    } else {
        & $python -m uvicorn app.main:app --host 127.0.0.1 --port $Port --no-access-log
    }
    if ($LASTEXITCODE) { throw 'Backend command failed.' }
} finally {
    foreach ($key in $original.Keys) {
        [Environment]::SetEnvironmentVariable($key,$original[$key],'Process')
    }
}
