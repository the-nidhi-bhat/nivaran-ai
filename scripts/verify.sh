#!/usr/bin/env bash
set -euo pipefail
python scripts/check_data.py
export PYTHONPATH=backend
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export NIVARAN_LLM_PROVIDER=none
export NIVARAN_USE_E5=1
export OMP_NUM_THREADS=2
export MKL_NUM_THREADS=2
python scripts/benchmark_unseen_m2.py
python -c "from scripts.benchmark_voice import main; raise SystemExit(main())"
python -m pytest backend/tests -q
printf '\nBackend verified. Run frontend install/typecheck/build separately in frontend/.\n'
