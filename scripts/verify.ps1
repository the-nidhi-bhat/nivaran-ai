$ErrorActionPreference = 'Stop'
python scripts/check_data.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:PYTHONPATH = 'backend'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$env:NIVARAN_LLM_PROVIDER = 'none'
$env:NIVARAN_USE_E5 = '1'
$env:OMP_NUM_THREADS = '2'
$env:MKL_NUM_THREADS = '2'
py -3.11 scripts/benchmark_unseen_m2.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
py -3.11 -c "from scripts.benchmark_voice import main; raise SystemExit(main())"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
py -3.11 -u scripts/benchmark_human_speech.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m pytest backend/tests -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'Backend verified. Check frontend separately: cd frontend; npm install; npm run typecheck; npm run build'
