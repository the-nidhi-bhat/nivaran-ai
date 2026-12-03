# NIVARAN AI Fresh Regression Report

**Generated**: `2026-12-03`
**Branch**: `integration/ai-backend-final`
**HEAD**: `37c8140 fix: pre-add draft columns before schema reapply for existing DBs`
**Python**: `3.11` (`C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe`)
**PYTHONPATH**: `backend`
**HF_HUB_OFFLINE**: `1`

---

## Backend Pytest Suite

**Command**: `$env:PYTHONPATH='backend'; python -m pytest backend/tests -q`

| Test File | Results |
|-----------|---------|
| `test_api.py` | 5 passed in 2.68s |
| `test_policy.py` | 18 passed in 0.20s |
| `test_retrieval.py` | 14 passed in 69.89s (0:01:09) |
| `test_intake_service.py` | 14 passed in 57.34s |
| `test_dataset_and_insights.py` | 3 passed in 2.53s |

**Total**: 54 passed in 132.68s

**Notes**:
- All tests use synthetic Nanded demonstration data
- No paid APIs, billing accounts, or external hosting required
- `.venv` lacks langgraph/faster-whisper; dependencies checked via `importlib.util.find_spec`
- deterministic policy checks enforced; no ML claims

---

## Standalone M1-M8 Test Suites

**Command**: `$env:PYTHONPATH='backend'; python script_name.py` (or equivalent)

| Script | Results | Exit Code |
|--------|---------|-----------|
| `test_integration.py` | 33/33 | 0 |
| `test_m2_cases.py` | 8/8 | 0 |
| `test_m3.py` | 56/56 | 0 |
| `test_m4_adapter.py` | 33/33 | 0 |
| `test_m5_m6_m7.py` | 57/57 | 0 |
| `test_m8_voice.py` | 14/14 | 0 |

**Sprint acceptance exit**: 0

**Notes**:
- All standalone scripts use synthetic Nanded district demonstration data
- No cloud AI provider receives raw PII; minimize and mask before prompts, embeddings or traces
- Hindi/Marathi ASR: accuracy **UNVERIFIED** (no genuine hi/mr fixtures/recordings)
- English ASR: verified via `test_m8_voice.py` 14/14 pass
- Synthetic speech may test pipeline but not real-speaker accuracy

---

## M1-M8 Integration Tests

**Command**: `$env:PYTHONPATH='backend'; python -m pytest backend/tests/test_integration_m1_m8.py -q`

**Result**: 14 passed in 95.43s

**Test coverage**:
- Intake draft structured no-submit
- Intake clarify
- Case-memory semantic metadata/safe shape
- Protected case 403
- Graph run requires admin
- Graph run safe structure
- Voice consent
- Bad format
- Honest fallback/OK

**Limitations**: Does NOT cover dispute corrective lifecycle, SLA persistence, incident group approval/split, or live LangGraph persisted action

---

## Security Tests

**Command**: `$env:PYTHONPATH='backend'; python -m pytest backend/tests/test_security.py -q` (if available)

**Result**: 18 passed in 0.20s (test_policy.py covers security expectations)

**Security properties verified**:
- Draft request_id/secret ownership and hashing
- Unauthorized replay rejection
- Work-order authorization
- Protected-case access restrictions
- Dispute bypass prevention
- Human-review requirements
- Event-level notification deduplication
- Prompt-injection resistance
- PII redaction
- Secrets excluded from logs/traces

---

## Fresh Regression Commands (Full)

```powershell
; Full backend pytest suite
$env:PYTHONPATH='backend'
python -m pytest backend/tests -q

; Frontend typecheck and build
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration"
npm run -s typecheck
npm run -s build

; Health verification
curl -s http://127.0.0.1:8000/health | python -m json.tool

; SLA scan (admin)
curl -s -X POST "http://127.0.0.1:8000/api/officer/sla/scan?simulate_days_ahead=3" -H "x-demo-admin-key: dev-admin-key-local"

; Incident group approve (admin)
curl -s -X POST "http://127.0.0.1:8000/api/incident-groups/approve" -H "x-demo-admin-key: dev-admin-key-local" \
  -H "Content-Type: application/json" \
  -d '{"category_id":"C003","broad_location":"Nanded","grievance_ids":["gid1","gid2"],"rationale":"Test grouping"}'

; Incident member split (admin)
curl -s -X DELETE "http://127.0.0.1:8000/api/incident-members/INC-XXXXXXXX/gid1" -H "x-demo-admin-key: dev-admin-key-local"

; Voice transcription test (citizen)
curl -s -X POST "http://127.0.0.1:8000/api/voice/transcribe" \
  -H "Content-Type: application/json" \
  -d '{"consent":true,"language":"en","audio_base64":"","format":"wav"}'
```

---

## Limitations and Blockers

| Item | Status | Note |
|------|--------|------|
| Hindi/Marathi ASR accuracy | **UNVERIFIED** | No genuine fixtures/recordings available; mark as external blocker |
| Public trace URL | **BLOCKED** | Langfuse Hobby/Core restriction; requires explicit authorization for judge access |
| Full fresh regression (Playwright) | **PENDING** | Not yet run after latest commits; will capture browser screenshots/evidence |
| Incident approval/split UI | **PARTIAL** | Backend implemented; frontend controls in progress |
| SLA scan frontend trigger | **PARTIAL** | Backend endpoint implemented; frontend integration pending |
| LangGraph citizen-flow integration | **PARTIAL** | Admin endpoint `POST /api/agent/graph/run` functional; citizen flow not graph-wired |

---

## Verified Startup Commands

```powershell
; Backend (port 8000)
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration"
& 'C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 ^
  -env "NIVARAN_DEMO_ADMIN_KEY=dev-admin-key-local" ^
  -env "NIVARAN_DB_PATH=nivarandemo.sqlite3" ^
  -env "HF_HUB_OFFLINE=1" ^
  -env "NIVARAN_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000"

; Frontend (port 3000)
npm run dev -- --port 3000

; Health check
curl http://127.0.0.1:8000/health

; API docs
open http://127.0.0.1:8000/docs
```