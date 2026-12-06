# Standalone NIVARAN Backend Package

## Requirements

- Windows 10/11
- Python 3.11
- Synthetic Nanded CSVs in `data/`
- Separately authorized read-only V2 geographic database

## Setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "backend"
$env:NIVARAN_DB_PATH = "nivaran.sqlite3"
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = "<random-value-at-least-32-characters>"
$env:NATIONAL_DB_PATH = "C:\approved\path\nivaran_geographic_handoff_v2.db"
$env:NIVARAN_LLM_PROVIDER = "none"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8001
```

- Health: `http://127.0.0.1:8001/health`
- Swagger: `http://127.0.0.1:8001/docs`
- OpenAPI: `openapi.json`

## Geographic asset

Set `NATIONAL_DB_PATH` to the separately distributed read-only V2 database.
Expected SHA-256: `C09502915EC2C572C2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`
Expected size: `408752128` bytes.
This is geographic reference coverage, not nationwide government deployment.

## Verification

```powershell
$env:PYTHONPATH = "backend"
python scripts\check_data.py
python -m pytest backend\tests -q
```

## Synthetic accounts

```powershell
python scripts\provision_demo_accounts.py --base-url http://127.0.0.1:8001
```
