# NIVARAN AI integration handoff

Updated: 2026-12-02
Branch: `integration/ai-backend-final`
Worktree: `C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration`
Base: `origin/develop` @ `e72e85f`; integration merge commit `fec08b0`
Backend owner: Samruddhi. Frontend owner: Arati. AI modules: Nidhi.

## Current state

The AI side is wired to the real FastAPI backend through
`backend/app/agents/backend_adapter.py` (in-process `TestClient`, configured
`NIVARAN_DB_PATH`). The graph performs intake -> clarification/confirmation ->
policy -> authorized backend action -> audit, and exports a sanitized local trace
when `NIVARAN_TRACE_DIR` is set. There is no mock success response and no invented
government integration.

Verified in this worktree:

- Normal flow: draft -> explicit confirmation -> real grievance ID -> assignment /
  persisted work order; duplicate confirmation returns 409.
- Protected case (`C010`): status `HUMAN_REVIEW`, no work order, no auto-close,
  excluded from incident candidates.
- Dispute: `fixed=false` persists `REOPENED` and the note; direct closure during a
  dispute is denied (`HUMAN_REVIEW`).
- Incident grouping keeps separate grievance IDs; membership is idempotent.
- SLA deadline is the Category Master value (3 days for the test category).
- E5 retrieval and lexical fallback return real historical IDs and honest modes.
- Local English ASR works with `faster-whisper:small`; the citizen must review/edit.
- Sanitized trace rejects planted raw fields and redacts token-like thread IDs.

## 2A/2B/2C hardening (current integration pass)

- **2A Draft idempotency:** `POST /api/grievances` accepts optional `request_id` + `request_secret`. Same request_id+same payload+DRAFT replays with `replayed:true` and rotates a recovery token only when request_secret matches the stored hash (schema v5 `draft_request_secret_hash`); request_id knowledge alone is insufficient (403). Different payload => 409; after confirm/advance => 409. Frontend offline draft stores/sends request_id/request_secret and retries safely.
- **2B Work-order completion:** direct and agent completion use transactional `complete_work_order_record` with eligibility checks (no DRAFT/CLOSED, no open dispute), conditional update, idempotent repeat 200, and audit-event consistency. Agent path requires admin and completion_note min 15 chars.
- **2C Notification outbox:** backend timestamp create/read-back was not reproducible as discrepant; `NotificationsPanel` now sends `event_key` on manual records for dedupe hardening. Event-level idempotency exists on `(grievance_id,channel,event_key)`.

## Blocked / watch items

- Previously reported backend defects B1-B9 were fixed in earlier integration-branch work; re-verify against latest backend before reopening. `BACKEND_ISSUES_FOR_SAMRUDDHI.md` remains historical evidence.
- War Room P0s still needing runtime proof: full E2E browser/DB/trace acceptance for all mandatory scenarios, public/privacy-safe trace sharing decision (Langfuse Hobby/Core cannot share public traces per War Room; local NIVARAN_TRACE_DIR is implemented), real Marathi/Hindi voice accuracy, E5 case-memory UI/runtime proof in officer flow, and complete frontend multilingual/accessibility polish.
- Do not claim browser E2E, public trace URL, or multilingual ASR accuracy without direct evidence.

## Commands (authoritative interpreter)

`C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe` has
`langgraph`, `sentence-transformers` and `faster-whisper`; the project `.venv`
does not. Use:

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
python -m pytest backend/tests -q
python scripts/sprint_acceptance.py
python scripts/scenario_b_sensitive.py
python scripts/scenario_g_dispute.py
python test_m2_cases.py
python test_m3.py
python test_m4_adapter.py
python test_m5_m6_m7.py
python test_m8_voice.py
python test_integration.py
```

Final standalone suites (2026-12-02): `test_integration.py` 33/33, `test_m2_cases.py`
8/8, `test_m3.py` 56/56, `test_m4_adapter.py` 33/33, `test_m5_m6_m7.py` 57/57,
`test_m8_voice.py` 14/14. Sprint acceptance exits 0 and reproduces the backend failures
as diagnostic evidence. The final backend pytest count is recorded in
`docs/integration/TEST_RESULTS.md`.

## Next actions

1. Backend owner fixes B1-B9; rerun `scripts/sprint_acceptance.py` and the two
   scenario scripts; `clear_dispute` must stop returning 500 and must not allow the
   agent feedback bypass.
2. Wire the frontend voice tile to a real transcription route (or keep the explicit
   "not transcribed" label); do not claim browser E2E before Arati's integration.
3. Add an authorized human-review approval endpoint and test it.
4. Decide whether to publish a sanitized trace; the public Gist method is documented
   in `docs/integration/OBSERVABILITY.md` but was not executed.
5. Re-run the full suite, update `TEST_RESULTS.md`, `API_CONTRACT_MATRIX.md` and this
   file, then review the diff before any commit. No push/merge to `develop`/`main`.

## Working tree

Modified: `.env.example`, `backend/app/agents/{backend_adapter,langgraph_orchestration}.py`,
`backend/app/analytics/rootcause.py`, `backend/app/intake/{classifier,service}.py`,
`backend/app/observability/trace.py`, `backend/app/retrieval/{embed,query}.py`,
`backend/app/voice/transcribe.py`, `backend/tests/test_intake_service.py`,
`docs/HANDOFF.md`, `docs/M4_CONTRACT_GAPS.md`, `evals/evaluation_harness.py`,
`test_integration.py`, `test_m2_cases.py`, `test_m3.py`, `test_m4_adapter.py`,
`test_m5_m6_m7.py`, `test_m8_voice.py`.

Untracked: `docs/integration/` (FRS, PLAN, API matrix, TEST_RESULTS, OBSERVABILITY,
BACKEND_ISSUES, this file), `scripts/sprint_acceptance.py`,
`scripts/scenario_b_sensitive.py`, `scripts/scenario_g_dispute.py`.

No commits, pushes, merges or branch changes were made during this integration pass.
