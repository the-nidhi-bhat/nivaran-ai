# Unified NIVARAN Backend Handover

## Verified state

- Workspace: `C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified`
- Branch: `integration/nivaran-v4-unified`
- Base verified commit: `c14bf4456b892b23597c5e34db468d226af2d6a0`
- Full result: 266 passing backend tests, 0 failures, 659.21 seconds
- API inventory: 111 operations across 105 paths
- Security/database focused result: 57 passing tests
- Python dependency check: `pip check` reported no broken requirements
- Git status: implementation changes remain uncommitted; no push was performed

## Independent startup

```powershell
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/health` and `http://127.0.0.1:8000/docs`.

Use the bootstrap or test-staff provisioning documented in `docs/API_CONTRACT.md`.
Never place the bootstrap token or session bearer token in a URL or public trace.

## Verification commands

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
py -3.11 scripts\benchmark_unseen_m2.py
py -3.11 -c "from scripts.benchmark_voice import main; raise SystemExit(main())"
py -3.11 -u -m pytest backend/tests --failed-first -q --tb=short
py -3.11 -m pip check
```

The Windows verification wrapper is `scripts\verify.ps1`; its Linux counterpart is `scripts\verify.sh`.

## Measurement evidence

- Unseen multilingual controls: 32 fixtures; 50.0% routine category accuracy; 100% protected recall;
  100% protected safe abstention. Hindi and Marathi road/school/transport/waste failures are measured
  as low confidence or misclassification and are not hidden.
- A 12-case local Qwen 0.5B run was executed. It generated weak or irrelevant Hindi/Marathi output,
  hallucinated ungrounded metadata, and is not used as the authoritative policy or category mechanism.
- The deterministic Category Master and fail-closed hybrid retrieval remain authoritative.
- Voice benchmark: no labeled human EN/HI/MR WAV files exist in the repository. Report:
  `reports/voice_benchmark.json`, with `wer: null`, `cer: null`, and no synthetic results presented
  as human WER/CER.
- Faster-whisper cache-only loading, upload consent, temporary-file cleanup, bad-format rejection,
  manual fallback and editable-transcript contracts are implemented and covered by tests.

## Release checklist

| Requirement | Status | Evidence |
|---|---|---|
| Keep 264-test baseline and API inventory | Completed | Final suite 266 passed; OpenAPI 111/105 |
| Multilingual AI quality verification | Partial | Real hybrid/E5 and deterministic measurements exist; no independent multilingual accuracy release threshold is certified |
| Genuine faster-whisper WER/CER | Partial | Local model/fallback implementation exists; human-labeled corpus absent, so WER/CER is `NOT_RUN` |
| Public sanitized observability | Partial | Local allowlisted trace and OTLP/HTTPS endpoint guard exist; judge-public publication still requires an authorized account |
| Nationwide geographic reference integration | Completed for local snapshot | Frozen V2 geographic database integrated and dataset snapshot preserved; not real nationwide government deployment |
| Four roles and account lifecycle | Completed | Citizen, officer, regional administrator and auditor authorization/lifecycle tests pass |
| Authentication, recovery and provisioning | Completed | Bearer sessions, password/recovery flows, staff provisioning, revocation and geographic scope are implemented |
| Protected-case safeguards | Completed | Sensitive/identity-hiding cases require human review and delegated protected access; no auto-close |
| Mock government dispatch/work order | Completed | Confirmed routine cases persist work orders, mock dispatch notification and sanitized audit outcome; no external delivery |
| Emergency guidance | Completed | Deterministic EN/HI/MR emergency guidance is emitted; explicitly states no service dispatch |
| ProofLock 2.0 | Completed | Officer assertion plus citizen confirmation remains required for routine closure; disputes block closure |
| Setu offline synchronization | Completed | Stable operations, persisted receipts and idempotent duplicate handling |
| Saathi assisted consent | Completed | Consent, bounded helper draft and represented-citizen confirmation boundary |
| Trust Trail and policy certificates | Completed | Sanitized event/audit and policy snapshot/certificate endpoints |
| RootCause Radar | Completed as candidate baseline | Human-review-only, category/temporal/geography/E5 safeguards; no duplicate precision claim |
| SLA Rescue | Completed as deterministic baseline | Read-only insights and idempotent persisted authorized regional-admin scan |
| Offline audio/sync/voice backend contracts | Completed | Backend upload, temporary audio handling and Setu sync contracts; frontend implementation remains outside scope |
| Cybersecurity remediation | Partial/implemented | TLS requirement and remote observability restrictions are documented; OTLP export rejects private/local destinations, bearer/tracking secrets are bearer/hashed, PII is allowlist-scrubbed |
| Dependency/security checks | Completed | `pip check` pass; no credential literal secret pattern found in source/config sample scans |
| Independent evaluation | Partial | 150-blind preparation and holdout process remain permitted only without sealed-label access |
| Database backup/restoration | Completed | Backup, restore, corrupt-backup rejection and reliability tests pass |
| API contract reconciliation | Completed | Canonical `/api` contract is preserved; 111 operations across 105 paths |
| Handover package | Completed | This document plus verification scripts and benchmark reports |

## Dataset integrity

The frozen V2 geography and data snapshot are synthetic Nanded district demonstration data.
The category, department and history files are SHA-256 checked locally:

- `data\grievance_category_master.csv`
- `data\department_directory.csv`
- `data\mock_grievance_history.csv`

The known V2 geographic snapshot digest recorded in prior verification remains:
`C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`.

## External blockers

1. WER/CER: genuinely blocked by missing consented/appropriately licensed labeled human speech.
2. Public observability: blocked only by the absence of an authorized zero-cost account and judge-public destination.
3. Independent sealed-benchmark score: blocked by the absence of authorized ground truth; predictions must not be scored against sealed labels.
4. Real government dispatch: not a hackathon requirement and intentionally omitted; synthetic mock webhooks are persisted and auditable.

## Git status

No commit or push was created in this session. The user changes and all newly repaired files remain uncommitted on
`integration/nivaran-v4-unified` at/after base commit `c14bf44`, preserving the existing worktree.
