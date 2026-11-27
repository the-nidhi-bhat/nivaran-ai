#!/usr/bin/env bash
set -euo pipefail
python scripts/check_data.py
PYTHONPATH=backend python -m pytest backend/tests -q
printf '\nBackend verified. Run frontend install/typecheck/build separately in frontend/.\n'
