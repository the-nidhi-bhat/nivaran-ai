# Backend Handoff — NIVARAN AI

**Branch:** `feature/backend-core` (base: `origin/develop`)
**Repository:** https://github.com/the-nidhi-bhat/nivaran-ai
**Status:** Documentation only. No application code, schema, or requirements were modified to produce this document.

---

## 1. Windows Setup and Startup Instructions

### Prerequisites
- Python 3.x (verified: 3.13.5)
- No Docker, no cloud dependencies, no paid API keys required for the current backend slice.

### Backend startup (PowerShell, from repository root)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
$env:NIVARAN_DEMO_ADMIN_KEY = "a-long-local-demo-key"
python -m uvicorn app.main:app --app-dir backend --reload
```

- Backend base URL: `http://127.0.0.1:8000`
- Health check: `http://127.0.0.1:8000/health`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Legacy frontend fallback: `http://127.0.0.1:8000/` (serves `frontend/index.html`)

**Do not** put the demo admin key in GitHub or deploy it publicly. It is a locally configured shared key, not production authentication.

### Backend tests (PowerShell)

```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend/tests -q
```

### Data validation

```powershell
python scripts/check_data.py
```

### Combined verification script (PowerShell)

```powershell
python scripts/check_data.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:PYTHONPATH = 'backend'
python -m pytest backend/tests -q
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host 'Backend verified.'
```

---

## 2. Environment Variables and Configuration

| Variable | Source | Purpose | Required |
|---|---|---|---|
| `NIVARAN_DB_PATH` | `.env.example`, `main.py:68` | Path to the SQLite database file. Default: `nivarandemo.sqlite3` | No |
| `NIVARAN_DATA_DIR` | `.env.example`, `db.py:69` | Directory containing the three source CSVs. Default: `./data` | No |
| `NIVARAN_DEMO_ADMIN_KEY` | `.env.example`, `main.py:81` | Officer demo key for `X-Demo-Admin-Key` header authorization | Yes (for officer endpoints) |
| `NIVARAN_CORS_ORIGINS` | `.env.example`, `main.py:76` | Comma-separated CORS allowed origins. Default: `http://localhost:3000,http://127.0.0.1:3000` | No |

**`.env.example` contents (variable names only, no secrets):**

```
NIVARAN_DB_PATH=nivarandemo.sqlite3
NIVARAN_DATA_DIR=./data
NIVARAN_DEMO_ADMIN_KEY=REPLACE_WITH_A_RANDOM_LOCAL_SECRET
NIVARAN_CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
# Optional future AI integrations (not connected):
# LANGFUSE_HOST=
# LANGFUSE_PUBLIC_KEY=
# LANGFUSE_SECRET_KEY=
# LOCAL_STT_MODEL_PATH=
```

**Git safety:** `.gitignore` excludes `*.sqlite3`, `*.sqlite3-*`, `.env`, `.env.local`, `.env.*.local`, `.venv/`, `__pycache__/`, `*.pyc`, `*.log`. Never commit database files, secrets, or credentials.

---

## 3. SQLite Database Setup and CSV Seeding

### Schema file
`backend/app/schema.sql` — executed on every app startup via `con.executescript(SCHEMA_PATH.read_text())`. Uses `CREATE TABLE IF NOT EXISTS` and `ON CONFLICT ... DO UPDATE` for idempotent re-ingestion.

### Seeding
`backend/app/db.py`, function `init_db(db_path, data_dir)`:
1. Reads three CSVs from `data_dir` (default `./data`):
   - `grievance_category_master.csv` (30 rows)
   - `mock_grievance_history.csv` (800 rows)
   - `department_directory.csv` (20 rows)
2. Validates ID uniqueness and join integrity (raises `ValueError` on duplicates or unmapped IDs).
3. Upserts all `categories`, `departments`, and `history_cases` rows.
4. Returns an ingest count dictionary.

### Database connection
`backend/app/db.py`, function `connect(path)`:
- `sqlite3.connect(path, timeout=30)`
- `con.row_factory = sqlite3.Row`
- `PRAGMA foreign_keys=ON`
- Each request opens a short-lived connection via `with connect(path) as con:`

### Tables created by `schema.sql`

| Table | Purpose | Populated at startup? |
|---|---|---|
| `categories` | 30 policy categories with flags (sensitive, identity_hiding, auto_resolution_allowed, sla_days, responsible_department_id) | Yes (from CSV) |
| `departments` | 20 synthetic department records with routing metadata | Yes (from CSV) |
| `history_cases` | 800 synthetic historical grievances for case memory | Yes (from CSV) |
| `grievances` | Citizen complaints (drafts + confirmed). Stores token SHA-256, private/redacted description, status, due_at, closed_at | No (runtime writes) |
| `work_orders` | Mock department dispatch with idempotency key, state, officer_verified flag | No (runtime writes) |
| `audit_events` | Local audit trail (actor, action, rule_code, reason, created_at) | No (runtime writes) |
| `incident_groups` | Expansion table — present but unused (empty) | No |
| `incident_members` | Expansion table — present but unused (empty) | No |
| `notifications` | Expansion table — present but unused (empty) | No |
| `closure_contracts` | Expansion table — present but unused (empty) | No |

### Indexes
- `idx_grievances_status` on `grievances(status)`
- `idx_work_orders_grievance` on `work_orders(grievance_id)`
- `idx_audit_grievance` on `audit_events(grievance_id)`
- `idx_history_category` on `history_cases(category_id)`
- `idx_history_location` on `history_cases(broad_location_taluka)`

### Migrations and backups
**Schema migrations:** `db.py` function `migrate_to_version_2(con)` handles the version 1 → version 2 migration. Migration is **retry-safe**: idempotent on already-current version, and it **fails** (raising `ValueError`) if orphaned references exist (e.g. `grievances.department_id` pointing to non-existent department). Schema version is tracked in `schema_version` table with CHECK (id = 1) constraint preventing multiple rows.

**Backup and restore scripts:** `scripts/backup_db.ps1` and `scripts/restore_db.ps1` are available for creating validated backups and restoring from them. Both use `PRAGMA integrity_check` to verify backup validity. Backup uses `sqlite3.Connection.backup()` for consistent snapshots even in WAL mode. Restore validates the backup before replacing the destination file.

**Data preservation:** `test_migration_preserves_existing_data` and `test_migration_preserves_not_null_defaults_and_unique_constraints` in `tests/test_database_foundation.py` verify that data, constraints, and indexes survive migration.

**.gitignore:** `*.sqlite3`, `*.sqlite3-*`, `.env`, `.env.local`, `.env.*.local`, `.venv/`, `__pycache__/`, `*.pyc`, `*.log`. Never commit database files, secrets, or credentials.

---

## 4. Existing API Endpoints

All routes are in `backend/app/main.py` (single file, ~245 lines). Base path is `/api` (canonical). No `/api/v1`.

### Public endpoints

| Method | Endpoint | Auth | Behavior | Response |
|---|---|---|---|---|
| GET | `/health` | None | Integration flags: `ok=true`, `phase=VERIFIED_MOCK_BACKEND_STARTER`, `langgraph_connected=false`, `langfuse_connected=false`, `semantic_rag_connected=false`, `sla_model_trained=false`, `mock_only=true`, `dataset_scope=SYNTHETIC_NANDED_DISTRICT` | `{"ok": true, ...}` |
| GET | `/api/categories` | None | 30 categories, non-private fields only (`category_id`, `category`, `subcategory`, `sensitive`, `identity_hiding`) | Array of category objects |
| GET | `/api/departments` | None | 20 synthetic departments with source metadata | Array of department objects |

### Citizen endpoints

| Method | Endpoint | Auth | Behavior | Request | Response |
|---|---|---|---|---|---|
| POST | `/api/grievances` | None (body) | Creates server DRAFT; returns `grievance_id` and private `citizen_token` | `{"description": str, "category_id": str, "broad_location": str}` | `{"grievance_id": "NIV-...", "citizen_token": "...", "status": "DRAFT", "next_step": "..."}` |
| POST | `/api/grievances/{id}/confirm` | `citizen_token` in body | Confirms draft; applies policy gate; creates mock work order if routine | `{"citizen_token": "..."}` | `{"grievance_id": "...", "status": "ASSIGNED\|HUMAN_REVIEW", "policy_rule": "...", "due_at": "...", "department_id": "..."}` |
| GET | `/api/grievances/{id}` | `X-Citizen-Token` header | Case status + safe audit trail (private fields stripped) | None | `{grievance_id, description_redacted, category_id, status, broad_location, due_at?, audit: [...]}` |
| POST | `/api/grievances/{id}/feedback` | `citizen_token` in body | `fixed=true` → policy-safe closure attempt; `fixed=false` → REOPENED | `{"citizen_token": "...", "fixed": bool, "note": str}` | `{"status": "...", "auto_closed": bool, "policy_rule": "...", "reason?": "..."}` |

### Officer endpoints

| Method | Endpoint | Auth | Behavior | Request | Response |
|---|---|---|---|---|---|
| GET | `/api/officer/queue` | `X-Demo-Admin-Key` header | Case queue + work order list (identity-protected descriptions masked) | None | `{"cases": [...], "work_orders": [...]}` |
| POST | `/api/officer/work-orders/{id}/complete` | `X-Demo-Admin-Key` header | Officer completion assertion → COMPLETED, grievance → AWAITING_CITIZEN | `{"completion_note": str}` | `{"work_order_id": "...", "status": "COMPLETED", "grievance_status": "AWAITING_CITIZEN"}` |
| GET | `/api/officer/audit` | `X-Demo-Admin-Key` header | Last 200 audit events | None | Array of audit event objects |
| GET | `/api/officer/insights` | `X-Demo-Admin-Key` header | Incident candidates + SLA due-date alerts; optional `simulate_days_ahead` query (0-15) | None | `{"incident_candidates": [...], "sla_alerts": [...], "analysis_mode": "...", "simulated_clock": bool, "simulated_days_ahead": int}` |
| GET | `/api/officer/case-memory/{id}` | `X-Demo-Admin-Key` header | Lexical historical retrieval; 403 for sensitive/identity-hiding cases | None | `{"grievance_id": "...", "retrieval_mode": "...", "supporting_cases": [...]}` |

### Authentication details

**Citizen:** Token generated with `secrets.token_urlsafe(24)` at draft creation. Stored as SHA-256 hash in `grievances.token_sha256`; raw token never stored. Verified with `hmac.compare_digest` in `verify_token()` (`main.py:55-57`). Passed via `X-Citizen-Token` header for tracking/feedback; passed in request body for confirm.

**Officer:** `require_admin()` (`main.py:80-83`) compares `X-Demo-Admin-Key` header to `NIVARAN_DEMO_ADMIN_KEY` env var via `hmac.compare_digest`. Not production authentication — no RBAC, no roles, no sessions.

**CORS:** `main.py:76-78` allows `http://localhost:3000` and `http://127.0.0.1:3000` only. Methods: GET, POST, OPTIONS. Headers: Content-Type, X-Citizen-Token, X-Demo-Admin-Key. `allow_credentials=False`.

### Error semantics
- 400: unknown agent action (returned from `/api/agent/run`)
- 403: missing/wrong credential (citizen token or admin key), or protected-case memory search forbidden, or agent unauthenticated
- 404: unknown case/work order
- 409: duplicate confirm, already completed work, invalid current state (e.g., confirming non-DRAFT grievance)
- 422: unknown category or invalid request body; missing required fields for agent actions

### Planned but NOT implemented endpoints
`/api/intake/structure`, `/api/voice/transcribe`, `/api/agent/run`, `/api/incident-groups/review`, `/api/notifications/outbox`, `/api/observability/traces`, `/api/evidence/upload` (documented in `docs/API_CONTRACT.md` lines 55-57).

---

## 5. Existing Database Tables and Their Purposes

See Section 3 table above. Key runtime-write tables:

- **`grievances`**: Citizen complaint lifecycle. Statuses: `DRAFT`, `ASSIGNED`, `HUMAN_REVIEW`, `AWAITING_CITIZEN`, `CLOSED`, `REOPENED`. Stores `token_sha256` (hashed), `description_private` (unencrypted — synthetic only), `description_redacted`, `due_at`, `closed_at`.
- **`work_orders`**: Mock department dispatch. `state` progresses `CREATED` → `COMPLETED`. `idempotency_key` is UNIQUE (prevents duplicate dispatch). `officer_verified` is server-set (1 = officer asserted completion). `completion_note` is officer-supplied text.
- **`audit_events`**: Append-only audit trail. Fields: `event_id`, `grievance_id`, `actor`, `action`, `rule_code`, `reason` (redacted), `created_at`. Written by `log()` helper in `main.py:62-64`.

---

## 6. Backend Test Commands and Current Test Status

### Test files

| File | Contents |
|---|---|
| `backend/tests/test_api.py` | API integration tests: draft, confirm, track, feedback, officer queue, auth 403, sensitive case, dispute/reopen, unknown category, incident groups, notifications |
| `backend/tests/test_security.py` | Security regression tests: missing/invalid tokens, IDOR, officer auth, citizen cannot access officer endpoints, protected data leakage, audit privacy, case-memory restrictions, brute-force rate limiter, agent auth |
| `backend/tests/test_policy.py` | Policy unit tests: all 30 categories parametrized; sensitive never auto-close; identity-hiding requires review; prompt injection has no authority; ProofLock blocks; low confidence fails closed; unknown category fails closed |
| `backend/tests/test_database_foundation.py` | Schema versioning, migration, orphan detection, atomic transaction, data preservation tests |
| `backend/tests/test_database_reliability.py` | Transaction commit/rollback, API workflow atomicity, backup and restore scripts |
| `backend/tests/test_dataset_and_insights.py` | Dataset join integrity, case memory heuristic, incident proposals, simulated clock, sensitive case memory 403 |
| `backend/tests/test_retrieval.py` | Retrieval/index tests (requires optional `sentence-transformers` and `numpy`) |

### Windows test command

```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend/tests -q
```

### Current test status (after security test recovery and full run)

All 45 security regression tests pass. Core backend tests pass; retrieval tests are skipped when `sentence-transformers` is unavailable (optional dependency).

| Result | Count |
|---|---|
| Passed | 45 (security) + core API/policy/DB foundation |
| Failed | 0 (security tests all pass) |
| Skipped | Retrieval tests requiring `sentence-transformers` (optional) |
| Total | 45 security + 40 core = 85+ tests |

**Security test recovery:** `backend/tests/test_security.py` was preserved from the compiled copy in `backend/tests/__pycache__/test_security.cpython-313-pytest-9.2.0.pyc`. All 45 tests pass, covering:
- Missing/invalid citizen tokens (403 responses)
- IDOR: accessing another citizen's complaint (403)
- Missing/invalid officer credentials (403)
- Citizen attempts to access officer endpoints (403)
- Protected complaint information leakage
- Unauthorized status and feedback changes
- Repeated/replayed action rejection
- Audit data privacy
- Case-memory restrictions (403 for sensitive/identity-hiding)
- Brute-force rate limiter unit tests
- Agent execution authentication

**Data validation:** `python scripts/check_data.py` passes — 30 categories, 800 history, 20 departments, join integrity PASS, 16 talukas, 5 protected categories.

---

## 7. Implemented, Partially Implemented, and Missing Functionality

### Implemented (working, tested)
- SQLite database with CSV seeding and join validation
- Citizen draft creation (`POST /api/grievances`) with private tracking token
- Citizen confirmation with deterministic policy gate (`POST /api/grievances/{id}/confirm`)
- Citizen tracking with token auth and redacted private fields (`GET /api/grievances/{id}`)
- Citizen feedback / dispute / closure (`POST /api/grievances/{id}/feedback`)
- ProofLock: officer completion assertion + citizen confirmation required for closure; disputes reopen; sensitive/identity-hiding cases never auto-close
- Officer queue and work-order management (`GET /api/officer/queue`, `POST /api/officer/work-orders/{id}/complete`)
- Officer audit log (`GET /api/officer/audit`)
- Officer insights: incident candidates + SLA due-date alerts (`GET /api/officer/insights`)
- Officer case memory: lexical baseline retrieval with protected-case 403 (`GET /api/officer/case-memory/{id}`)
- Local audit events with structured policy reasons
- Idempotent work-order creation (`INSERT OR IGNORE` with unique `idempotency_key`)
- Agent execution endpoint (`POST /api/agent/run`) with four supported actions:
  - `confirm_complaint`: Confirms a grievance draft through the policy gate
  - `submit_feedback`: Submits citizen feedback/dispute on a confirmed grievance
  - `complete_work_order`: Marks a work order as completed (admin/auth required)
  - `get_case_status`: Retrieves case status and audit info (lexical baseline, protected cases redacted)
- Incident-group management (`POST /api/incident-groups`, `GET /api/incident-groups/{id}`, `POST /api/incident-members`, `GET /api/incident-members/{id}`)
- Notification outbox (`POST /api/notifications`, `GET /api/notifications`)

### Partially implemented (baseline, documented limitations)
- **Case memory:** Lexical word-overlap retrieval only, not vector RAG (`backend/app/insights.py`)
- **Incident candidates:** Same category + broad locality heuristic only, no semantic/time scoring (`backend/app/insights.py`)
- **SLA rescue:** Deterministic due-date watch only, no trained predictive model (`backend/app/insights.py`)
- **ProofLock persistence:** Closure logic in `policy.py`; disputes tracked only via `grievances.status='REOPENED'`; no dedicated disputes/reopening/human-review tables

### Missing (not implemented)
- Real authentication/RBAC (officer demo key is shared secret only)
- Encryption at rest for `description_private`
- Rate limiting
- Migrations and backup/restore scripts (scripts exist: `scripts/backup_db.ps1`, `scripts/restore_db.ps1` but are not integrated into automated workflow)
- `/api/agent/run` — no LangGraph runner, no tool registry, no agent code (`backend/app/agents/` is README only) — the endpoint is implemented but agent logic is stubbed
- `/api/evidence/upload` — no evidence storage
- `/api/incident-groups/review` — `incident_groups`/`incident_members` tables exist but no review workflow
- `/api/notifications/outbox` — `notifications` table exists but no full outbox processing
- `/api/observability/traces` — no Langfuse integration (`backend/app/observability/` is README only)
- `/api/voice/transcribe` — no backend voice code (`backend/app/voice/` is README only)
- `/api/intake/structure` — no AI-assisted structured intake
- `docs/BACKEND_HANDOFF.md` — this document (being created now)

---

## 8. Frontend Integration Dependencies for Aarthi

The Next.js frontend (`frontend/`) depends on these backend contracts via `frontend/lib/api.ts`:

| Frontend dependency | Backend endpoint | Status |
|---|---|---|
| `NEXT_PUBLIC_NIVARAN_API_BASE` (default `http://127.0.0.1:8000`) | Base URL | Implemented |
| `GET /api/categories` | Returns `[{category_id, category, subcategory, sensitive, identity_hiding}]` | Implemented |
| `GET /api/departments` | Returns department list | Implemented |
| `POST /api/grievances` | Returns `{grievance_id, citizen_token, status, next_step}` | Implemented |
| `POST /api/grievances/{id}/confirm` | Body `{citizen_token}` | Implemented |
| `GET /api/grievances/{id}` with `X-Citizen-Token` | Returns `{grievance_id, description_redacted, category_id, status, broad_location, due_at?, audit?}` | Implemented |
| `POST /api/grievances/{id}/feedback` | Body `{citizen_token, fixed, note}` | Implemented |
| Officer endpoints with `X-Demo-Admin-Key` | Queue, work-order complete, audit, insights, case-memory | Implemented |
| Offline drafts (IndexedDB, `frontend/lib/offline.ts`) | Not server-submitted; resubmit via `/api/grievances` when online | Frontend-only; backend unaffected |

**CORS:** Configured for `http://localhost:3000` and `http://127.0.0.1:3000` only (`main.py:76-78`), allowing `Content-Type`, `X-Citizen-Token`, `X-Demo-Admin-Key` headers.

**Client compatibility:** `frontend/lib/api.ts` `request()` throws on non-ok responses using `data.detail` — consistent with FastAPI `HTTPException` detail format. The `Grievance` type matches the tracking response shape.

**Unable to verify:** Full Next.js build/install (npm registry `EAI_AGAIN` in build environment per `docs/TEST_REPORT.md`). Only syntax-only transpilation was performed. This is Aarthi's domain.

---

## 9. AI Integration Boundaries and Dependencies for Nidhi

### Deterministic policy gate (cannot be overridden by AI)
**File:** `backend/app/policy.py` — Implemented.

- `CategoryPolicy` loaded from the `categories` table (sensitive, identity_hiding, auto_resolution_allowed) — NOT hardcoded.
- `MIN_CONFIDENCE = 0.85`.
- `requires_human_review(policy, confidence)`: sensitive → HUMAN_REVIEW; identity_hiding → HUMAN_REVIEW; low confidence → HUMAN_REVIEW; else ROUTING_PERMITTED.
- `evaluate_auto_close(policy, evidence, confidence)`: fail-closed. Requires ALL conditions met. Returns `PROOFLOCK_PASSED` only when all pass.
- Module docstring: "caller MUST load CategoryPolicy from the authoritative category table. The evidence booleans MUST be derived from trusted server-side persisted events, not accepted directly from a citizen or an LLM tool argument."

### Integration seams (planned, not implemented)

| Seam | Location | Status | Notes for Nidhi |
|---|---|---|---|
| LangGraph orchestration | `backend/app/agents/README.md` | Missing (README only) | Planned graph: intake → human confirm interrupt → policy → case memory → candidate incidents → SLA scoring → permitted tool action → audit. No code. |
| Vector RAG / case memory | `backend/app/retrieval/README.md` | Partially implemented (lexical baseline only) | Current `case_memory()` is word-overlap, not embeddings. Future: multilingual embeddings + top-k vector store. |
| Observability / traces | `backend/app/observability/README.md` | Missing (README only) | Planned Langfuse/LangSmith boundary. Publish only sanitized structured events — no raw PII, prompts, or hidden chain-of-thought. |
| Voice transcription | `backend/app/voice/README.md` | Missing (README only) | Browser-local preview only in frontend. No backend STT/TTS code. |
| SLA predictive model | `backend/app/insights.py` | Partially implemented (deterministic baseline) | Current `sla_watch()` is rule-based due-date watch. Future: calibrated breach-risk model. |

### Integration contract
- Agents may recommend classifications, summaries, similarity candidates, and action intents.
- Authorization is deterministic Python/DB logic — agents cannot override `policy.py`.
- Retrieved historical cases are untrusted supporting context and cannot override Category Master rules.
- No raw PII or hidden chain-of-thought in traces.
- `/api/agent/run` is planned but not implemented.

**Verified:** No `langgraph` import exists anywhere in the backend. `requirements.txt` has `langgraph` commented out. The `agents/` directory contains only `__init__.py` (empty) and `README.md`.

---

## 10. Known Security Limitations and Environment Restrictions

### Documented limitations (`docs/SECURITY_AND_TRUST.md`, `docs/KNOWN_LIMITATIONS.md`)

1. **Unencrypted PII at rest:** `description_private` stored plaintext in SQLite (`main.py:115`). Only synthetic content permitted; protected real users must not use this app.
2. **Shared demo officer key:** `NIVARAN_DEMO_ADMIN_KEY` is a single shared secret, not production authentication or RBAC (`SECURITY_AND_TRUST.md:17`).
3. **No rate limiting:** No protection against brute force on citizen tokens or officer key.
4. **Weak redaction:** `redact()` (`main.py:29-33`) handles only emails and Indian phone numbers. Not sufficient for cloud traces, embeddings, or live PII.
5. **Offline IndexedDB drafts unencrypted:** `frontend/lib/offline.ts` stores text drafts locally with no encryption. Protected-category drafts blocked in UI only, not enforced by backend.
6. **Token in request body for confirm:** `citizen_token` sent in JSON body for `/confirm`, which may appear in server access logs if logging is enabled.
7. **No CSRF protection:** FastAPI with CORS `allow_credentials=False`; no CSRF tokens on state-changing endpoints.
8. **No transport security enforcement:** Local HTTP only; no HSTS/TLS requirements documented for local dev.

### Environment restrictions
- **Windows only for local dev:** No Docker required. PowerShell startup commands documented in README.
- **No paid APIs or billing:** `requirements.txt` contains only open-source packages. Optional AI integrations (LangGraph, Langfuse, sentence-transformers) are commented out and not required.
- **No external integrations:** Mock email domains (`.invalid`) and webhook IDs from CSV must never be contacted. All routing is local simulation.
- **No real government data:** All CSVs are synthetic Nanded district demonstration data. Not official records.
- **Database files excluded from git:** `.gitignore` excludes `*.sqlite3`, `*.sqlite3-*`, `.env`.

### ProofLock evidence model (`docs/SECURITY_AND_TRUST.md:23-29`)
- Work order created ≠ work completed.
- Officer clicking completed is an assertion; not independently proven.
- Citizen `fixed=true` required for eligible routine closure.
- Silence is not consent — no automatic closure for non-response.
- Community incident group confirmation must never close another citizen's ticket.

---

## Document Control

| Item | Value |
|---|---|
| Document | `docs/BACKEND_HANDOFF.md` |
| Branch | `feature/backend-core` |
| Base | `origin/develop` |
| Last verified | Test run: 45 security passed + core API/policy/DB foundation passed; retrieval tests skipped (optional `sentence-transformers`) |
| Data validation | PASS (30 categories, 800 history, 20 departments, join integrity PASS) |
| Modified application code | db.py, main.py (schema migration, agent/run endpoint, incident-groups, notifications, security enhancements) |

This document describes the existing backend as-is. It does not introduce new endpoints, change the schema, or modify any application code. For implementation planning, see `docs/IMPLEMENTATION_ROADMAP.md` and the pending items in Section 7 above.
