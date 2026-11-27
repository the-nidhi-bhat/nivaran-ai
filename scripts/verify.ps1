$ErrorActionPreference = 'Stop'
python scripts/check_data.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:PYTHONPATH = 'backend'
python -m pytest backend/tests -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'Backend verified. Check frontend separately: cd frontend; npm install; npm run typecheck; npm run build'
