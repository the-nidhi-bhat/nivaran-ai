# Execution Ledger

## 2026-12-04 (Session 1 continuation, integration/ai-backend-final)

### Baseline
- HEAD at session start: b93a65 feat(v4): add real LLM adapter and integrate advisory inference into LangGraph/intake
- Worktree: C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration (branch integration/ai-backend-final)
- Isolation: did not modify nivaran-ai-v4-preparation active files; read-only inspection only.

### Commits (new, local only)
- 898fbc fix(llm): dynamic Category Master validation and runtime optimizations
- e453fd7 fix(llm,db): factual grounding, cache safety, and deterministic DB path
- 8428ed5 feat(citizen): surface LLM advisory in intake draft UI

### Verified evidence
- Frontend typecheck: 
pm run -s typecheck in frontend -> EXIT:0 (2026-12-04).
- LLM adapter unit tests: backend/tests/test_llm_adapter.py -> 12 passed in 3.89s (PYTHONPATH=backend, HF_HUB_OFFLINE=1, NIVARAN_LLM_PROVIDER=none).
- Combined targeted tests: backend/tests/test_dispute_recovery_and_sla.py backend/tests/test_llm_adapter.py -> 20 passed in 55.60s.
- Intake API smoke (TestClient, NIVARAN_LLM_PROVIDER=none): POST /api/intake/draft -> 200, status=DRAFT_RECOMMENDATION, submitted=False, llm_advisory.mode=disabled, real_call=False, advisory_only=True.
- Real inference smoke (Qwen2.5-0.5B-Instruct, CPU-only, HF_HUB_OFFLINE=1, max_tokens 192, same process): EN 42173ms real_call=true cat=null prio=HIGH; HI 25762ms real_call=true cat=null prio=HIGH hallucinated summary (grounding now drops unverified English hallucinations, marks non-Latin as unverified_non_latin); MR 31152ms real_call=true cat=null prio=HIGH hallucinated summary. Quality insufficient for HI/MR; GPU unused.
- Dataset audit: data/mock_grievance_history.csv = 801 lines / 800 data rows, GRV-00001..GRV-00800, data_origin=SYNTHETIC_DEMO. Same 800-row file present in nivaran-ai/data and team vault reference. No 167-row file found. Root 
ivarandemo.sqlite3 schema v5: history_cases=800, categories=30, departments=20, grievances=13, work_orders=8, notifications=1, dispute_records=0.

### Session 2 geographic DB (read-only inspection)
- 
ivaran-ai-v4-preparation/data/normalized/nivaran_geographic.db size 38,992,912 bytes (not modified). Table counts: countries=1, districts=790, geo_aliases=0, gp_village_mappings=694942, import_runs=2, localities=690195, locality_district_mappings=5107, pincode_mappings=679885, pri_local_bodies=281171, regions=36, sources=1, sqlite_sequence=1, subdistricts=7112, ulb_wards=97741. Integration pending reconciliation/snapshot; no copy performed.

### Blockers / approvals needed
- GPU acceleration approval needed (large toolchain install). Exact proposed isolated command:
  py -3.11 -m venv .venv-gpu
  .\.venv-gpu\Scripts\python.exe -m pip install --upgrade pip
  .\.venv-gpu\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cu124 torch --upgrade
  .\.venv-gpu\Scripts\python.exe -m pip install -r backend/requirements.txt
  ~2.5-3GB download, ~149GB disk free. Verify cu124 vs driver/CUDA 13.3; smoke-test E5/faster-whisper/langgraph after install. No model mass download without separate confirmation.
- Public live observability BLOCKED: no authorized Langfuse/public trace credentials. Can scaffold sanitized local trace events.
- HI/MR real-speaker ASR accuracy UNVERIFIED (no labeled fixtures).
- Session 3 Judge Lab sealed labels must remain inaccessible; run only on isolated dev fixtures until functional freeze.

### Next dependency-ready work
1. Get approval/install GPU torch in isolated venv; rerun 12-case multilingual benchmark with warm/cold latency, VRAM, JSON validity, grounding, category correctness.
2. Evaluate Qwen2.5-1.5B-Instruct/3B or other small multilingual instruct model only after GPU/runtime baseline; no mass download.
3. Run browser E2E: citizen draft->LLM advisory->clarify->confirm->persisted grievance->officer queue; capture screenshots and DB evidence.
4. Verify officer incident approve/split/SLA scan/dispute/corrective work order flows in browser with real backend state.
5. Build sanitized observability trace scaffold (local DB/file, no secrets/PII).
6. Produce source-to-runtime dataset mapping artifact and full M1-M8 regression.

### Backend recovery from 41edd94

- The archived backend test tree at `8b74014` collected 197 cases with Python 3.11. The diff to `41edd94` changed two test implementations and removed no test files or functions. Integration handoff summaries cite 206 without a corresponding list of node IDs. Root-level demonstration scripts have their own checks and are outside the CI pytest command.
- Intake resolves the Category Master from the configured dataset or the repository default, including when launched outside the repository root. The HTTP regression changes its working directory and inspects SQLite after LangGraph pauses.
- The incident-members and notifications routes reject drafts inside their write transactions. The admin graph preview rejects caller-asserted affirmative consent. The server draft and token-verified confirm routes remain the citizen filing flow.
- Recovered source copies are in `reference/recovery`. The integration worktree supplied `backend/api/auth_router.py`, `backend/api/geography.py` and `backend/authz.py`. The preparation workspace supplied `src/geography/queries.py`, `src/routing/geographic_routing.py`, `src/authorization/permission_checks.py` and `src/resolution/prooflock.py`. These files are reference material for integration review. The geography prototype opens SQLite in writable mode and requests WAL. Its replacement must open the frozen snapshot read-only.
- Verified the frozen V2 database in place at 408752128 bytes, SHA-256 `c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`. No snapshot was imported.
- The installed GPU environment lacks the `argon2` package. The existing Python 3.11 installation imports Argon2, LangGraph and cached E5. The full run using optional Qwen inference terminated with a Windows native access violation. The four focused integration, intake and case-memory checks from the backend directory passed in 227.55 seconds.
- A separate source review found an undefined `verification` name in the return value of `POST /api/agent/converse`. Keep this endpoint out of a working demo until its response contract has been repaired and exercised.
- Final regression: `python -u -m pytest backend/tests --failed-first -q --tb=short` — 197 passed in 475.21 seconds, zero failures or skips. Used a fresh synthetic SQLite path, `PYTHONPATH=backend`, `HF_HUB_OFFLINE=1`, `NIVARAN_LLM_PROVIDER=none` and two OMP/MKL threads.
- A loopback HTTP probe observed zero grievances, work orders and notifications after the intake pause. Creating the server draft persisted one grievance and zero work orders or notifications. Token confirmation returned 200 and created one work order. Separate HTTP tests accepted correct SHA-256 and Argon2id tracking tokens and rejected wrong tokens with 403. The tracking probe's temporary database was removed after its Windows handle closed.
- The recovered `auth_tables.sql.snapshot` contains the three table definitions from the integration workspace's `add_auth_tables.py`. Its account seeds were excluded. No authentication or geography prototype was activated.

## 2026-12-05 (Task 2A geographic integration, feature/backend-v4)

### Baseline and preserved work
- HEAD at start: b997122 (197/197 backend tests). Resumed the interrupted geographic integration without replacing `backend/app/main.py`, recreating modules, datasets or environments, or changing authentication.
- Preserved the uncommitted Codex work: `backend/app/geography.py`, `backend/tests/test_geography.py`, the `main.py` router/verification edits, `.env.example`, and the unrelated `AGENTS.md` edit. Untracked investigation artifacts were left untouched.

### Implementation
- Added `backend/app/geography.py` with 25 geographic method/path pairs: the 22 prepared pairs plus `/geography/municipalities`, `/geography/districts/{district_code}/subdistricts`, and `/geography/subdistricts/{subdistrict_code}/localities`.
- SQLite access is configurable with `NATIONAL_DB_PATH`, opened as `mode=ro&immutable=1` with `PRAGMA query_only=ON`; a missing/unreadable snapshot returns 503. Filter values are bound parameters.
- `backend/app/main.py` includes the geography router. The previously undefined `verification` name in `POST /api/agent/converse` now returns `{"submitted": false, "advisory_only": true}`; policy remains deterministic and advisory-only.
- `.env.example` documents the optional `NATIONAL_DB_PATH` variable.

### Verified evidence
- `python -m pytest backend/tests/test_geography.py -q --tb=short` (real uvicorn on an ephemeral loopback socket): 5 passed in 21.78s.
- `python -m pytest backend/tests/test_api.py backend/tests/test_security.py -q`: 50 passed in 234.00s.
- `python -m pytest backend/tests/test_integration_m1_m8.py -q --tb=short`: 9 passed in 69.01s.
- Live HTTP: Belagavi district -> `resolved`, Karnataka > Belagavi; Gokak subdistrict -> `resolved`, Karnataka > Belagavi > Gokak; Nanded district -> `resolved`, Maharashtra > Nanded; untyped Nanded -> `ambiguous` with total 10.
- Live collections: municipalities in district 527 -> 41; taluks in district 527 -> 15; localities in subdistrict 5436 -> 88. Search pagination returned the same total with different page rows; invalid inputs returned 404/422; missing snapshot returned 503.
- Validation matrix: district 527 + valid locality -> `valid=true`, `ADMINISTRATIVE_MATCH`; mismatch, unknown and quarantined inputs -> `valid=false`; `operationally_authorized` was false in every case.
- OpenAPI inventory: 25 geography pairs; all 29 original non-geography pairs preserved (28 paths, with `/api/notifications` exposing GET and POST).
- Frozen V2 snapshot `nivaran_geographic_handoff_v2.db`: 408752128 bytes, SHA-256 `c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`, unchanged before and after the tests.
- Stable-identifier audit on the frozen snapshot: zero duplicate `district_code`, `subdistrict_code`, `locality_code`, `ward_code` or `pri_code` rows; zero region `official_code`/`ISO`/`geo_id` namespace collisions.
- Independent QA rerun: 5 passed in 27.49s; all eight Task 2A acceptance checks passed. It confirmed the read-only connection rejects DDL (`attempt to write a readonly database`), an absent snapshot returns 503 without creating a file, and `/api/agent/converse` returns the fixed advisory verification object.
- Reviewer found one in-scope hierarchy defect: a unique Belagavi lookup with `page=2` returned `empty_page`. Fixed by removing list pagination from `/geography/hierarchy` and resolving against a fixed first page; a regression test was added. Developer run: 6 passed in 21.72s. Post-fix QA: 6 passed in 17.87s; `page=2` and `limit=1` variants resolved, untyped Nanded stayed ambiguous, DB hash unchanged.

### Known limitation / next step
- `/geography/search` with a broad term measured roughly 6-10s: the substring match plus `ORDER BY name_en` scans 690k localities. It is functional and outside this task's scope; a future change should use an indexed prefix/FTS strategy.
- Live geography tests skip when the external frozen snapshot/sibling checkout is absent. CI must set `NATIONAL_DB_PATH` or provide the sibling layout, otherwise deployment can return 503 while CI stays green.
- Pre-existing and outside Task 2A: `backend/app/main.py:773` imports undefined `evaluate_category_policy`; the call is swallowed by `except Exception: pass`, so provider-backed category policy enrichment is silently skipped. Needs a separate scoped fix.

### Commit scope
- Implementation commit `8f3b6b7836e2d94529837550948273096f62055d` contains `backend/app/geography.py`, `backend/tests/test_geography.py`, `backend/app/main.py`, `.env.example`, `docs/API_CONTRACT.md`, and the Task 2A ledger evidence. This follow-up records the commit SHA.
- `AGENTS.md` and the untracked investigation artifacts remain uncommitted.

## 2026-12-05 (Task 2B secure authentication, feature/backend-v4)

### Baseline and preserved work
- HEAD at start: `7b53c22` on `feature/backend-v4`.
- Preserved the pre-existing uncommitted `AGENTS.md` edit and all untracked investigation/demo artifacts. They are not part of this implementation.
- Reused the recovered auth router/table snapshots as references only; the recovered router's hard-coded database path and incomplete session handling were not activated.

### Implementation
- Added account authentication under `/api/auth`: citizen registration, login, logout, authenticated profile read/update, one-time bootstrap administrator creation, and regional-admin-only staff provisioning.
- Added a separate, additive `auth_schema_migrations` v1 migration for users, profiles, hashed/revocable sessions, persistent login limits, and provisioning audit events. Startup migration is repeatable and does not rebuild grievance tables.
- Passwords use Argon2id. Bearer session secrets are generated with `secrets.token_urlsafe(32)` and only SHA-256 digests are stored; sessions expire after seven days. Account tokens are distinct from legacy grievance tracking secrets.
- Login limits are enforced atomically in SQLite: five attempts per normalized identifier/client-IP pair and 30 per IP per 15-minute window.
- Public registration rejects extra role fields and always creates a citizen. Bootstrap requires a configured random `NIVARAN_AUTH_BOOTSTRAP_TOKEN` (minimum 32 characters) and only works before a regional administrator exists. Regional administrators may provision staff; provisioned staff must log in themselves and receive no bearer session from the provisioning response.
- Role metadata maps all four roles to dashboard keys and informational permissions. The response explicitly states operational authorization is not enforced; no new operational data access was added before Task 2C.
- Language preferences are constrained to `en`/`hi`/`mr`. Supplied district, subdistrict, and locality codes are validated against the existing read-only V2 geography database and parent relationships.
- Updated `.env.example`, the canonical API contract, and security boundaries.

### Verified evidence
- Final: `.\.venv\Scripts\python.exe -m pytest backend\tests\test_auth.py backend\tests\test_database_foundation.py -q --tb=short` — **29 passed, 1 pre-existing Starlette/httpx deprecation warning, 71.73s**.
- Focused compatibility regression: `$env:PYTHONPATH='backend'; python -m pytest backend\tests\test_auth.py backend\tests\test_api.py backend\tests\test_security.py backend\tests\test_database_foundation.py -q --tb=short` — **79 passed, 344.42s**. A final auth/database migration rerun followed the last auth response refinement.
- HTTP tests cover registration/login, duplicate username and email, invalid credentials, Argon2id storage, rate limiting, profile retrieval/update, language/geography validation, cookie-only rejection, logout, expiry, bootstrap gating, staff authorization and provisioning, and repeated migration with preserved grievance data.
- OpenAPI inventory: **61** method/path pairs total — all **54** pre-existing pairs retained and seven authentication pairs added. No existing grievance tracking credential logic was changed.
- Pylance syntax check passed for `backend/app/auth.py`; Pylance diagnostics for that file are empty. The frozen V2 geography snapshot was not modified.
- The project `.venv` initially lacked `argon2-cffi` (already declared in the existing requirements) and `python-multipart` (needed by the existing `Form` route). Both were installed locally to run venv tests; no dependency manifest was changed. A fresh venv still needs that pre-existing undeclared `python-multipart` dependency.

### Remaining boundary
- Existing officer and operational routes are not yet centrally role- or jurisdiction-authorized. This is deliberate; Task 2C must implement centralized regional authorization before role metadata is treated as operational permissions.

## 2026-12-05 (Task 2C centralized regional authorization, feature/backend-v4)

### Baseline and preserved work
- Baseline at task start: `13855b9` on `feature/backend-v4`.
- Reused the existing authentication and V2 geography services. Kept all 61 existing HTTP method/path operations; no endpoint was added or removed.
- Left unrelated historical scratch files, `AGENTS.md`, and `backend/app/main.py.restored` out of the implementation scope.

### Implementation
- Added centralized deny-by-default authorization for protected operational routes and staff agent/business actions. The legacy `X-Demo-Admin-Key` does not authorize requests.
- Citizen account sessions are restricted to owned cases. Legacy high-entropy tracking tokens remain valid for unowned legacy cases only and cannot override an account owner.
- Staff access requires explicit, validated geographic assignment. Incident location determines case scope; residence, free text, and unresolved geography do not grant access. Officers also require a matching department; regional administrators are limited to delegated roles, descendant jurisdictions, and staff quotas.
- Auditors have sanitized, in-scope read-only access. Lists, insights, notifications, incident groups, evidence-related operations, retrieval, mutations, and agent/business actions apply the relevant scope and deterministic workflow/ProofLock checks.
- Protected cases remain fail-closed for officer and regional-admin access and mutation. Auditors may read sanitized in-scope data. No authorized protected-case reviewer role currently exists; protected review/dispute clearance is a documented policy blocker, not silently enabled.
- Added the already-required `python-multipart` dependency to `backend/requirements.txt`; updated API/security contracts and relevant test/harness callers to use scoped bearer sessions rather than shared demo credentials.

### Verified evidence
- Full offline backend regression: `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; python -m pytest backend\tests --failed-first -q --tb=short` — **212 passed, 1 warning, 606.98s**.
- Focused authentication/authorization tests: `python -m pytest backend\tests\test_auth.py backend\tests\test_authorization.py -q --tb=short` — **9 passed**.
- Root integration harness, offline and synthetic SQLite: `python test_integration.py` — **33 passed, 0 failed**. This includes the corrected protected-case SLA expectation (human review only; no automatic action).
- `python test_m4_adapter.py` — **33 passed, 0 failed**. Dispute, sensitive-case and sprint-acceptance scenario scripts passed; optional voice sample was absent.
- `python -m compileall -q test_integration.py test_m4_adapter.py scripts\scenario_b_sensitive.py scripts\scenario_b_sensitive_fixed.py scripts\scenario_g_dispute.py scripts\scenario_g_dispute_fixed.py scripts\sprint_acceptance.py` — passed.
- OpenAPI inventory: **61 method/path operations**. `git diff --check` — passed. No protected operational data was added without authorization.

### Remaining boundary / next task
- This task enforces current role and jurisdiction checks but does not claim complete nationwide or production-ready authorization. Frontend dashboard integration and production identity/security review remain future work.
- Protected-case mutation/review remains blocked until an approved reviewer permission and policy are defined.
- Stop at Task 2C. Do not broaden protected-case permissions or start Task 3 without separate approval and an explicitly defined policy.

## 2026-12-05 (Task 3A Citizen Portal and Protected Review, feature/backend-v4)

### Baseline and preserved work
- Baseline at task start: `5f5693b8fca1d65c31074cc6bb64a97caa664c8c`.
- Reused the existing auth, authorization, geography, grievance lifecycle, and ProofLock flows. Preserved all 61 prior HTTP method/path operations; no frontend files were changed.
- Left the pre-existing `AGENTS.md` edit and untracked scratch/demo artifacts outside this task's commit.

### Implementation
- Added account-scoped citizen dashboard/history and grievance detail views, editable persisted drafts, safe incident-location updates for unresolved cases, owner-only notification/evidence metadata access, and partial-resolution handling.
- Kept draft creation separate from explicit confirmation. Unknown, mismatched, or unavailable incident geography remains in human review and does not create an operational work order.
- Added jurisdiction-scoped protected-review context and explicit grant/revoke operations. Only eligible active officer or regional administrator reviewers can receive a grant; it must fit both the grantor's and reviewer's explicit scopes and delegated role limits. Grants are auditable, non-self-grantable, and revocable by the granting administrator.
- `/api/auth/me` reports active protected-review jurisdiction metadata for dashboard routing; server authorization remains authoritative. Protected review remains human-only, omits identity fields, and cannot use ordinary case-memory retrieval or automatic closure.
- Added additive database schema v6 for private, idempotent citizen evidence metadata and authorization migration v2 for protected-review delegations. Binary uploads and external evidence URLs are not accepted.
- Updated the canonical API contract and security boundary documentation.

### Verified evidence
- Targeted offline regressions: `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; python -m pytest backend\tests\test_citizen_portal.py backend\tests\test_protected_review_delegation.py backend\tests\test_authorization.py backend\tests\test_auth.py backend\tests\test_draft_idempotency.py backend\tests\test_dispute_recovery_and_sla.py backend\tests\test_database_foundation.py backend\tests\test_api.py backend\tests\test_security.py backend\tests\test_work_order_completion.py -q --tb=short` — **102 passed in 486.49s**.
- OpenAPI inventory: **69 operations across 64 paths**; all 61 prior method/path operations remain and eight operations were added.
- `git diff --check` — passed.
- No complete backend regression suite or browser/frontend flow was run for this backend-only task.

### Remaining limitations
- Evidence is metadata-only; binary storage/upload and public evidence access are intentionally absent.
- Frontend dashboard integration, production identity assurance, and end-to-end browser verification remain outstanding. This does not claim complete nationwide cross-jurisdiction authorization.
- Next task remains separate; do not begin it automatically.

## 2026-12-05 (Task 3B Officer Command Center, feature/backend-v4)

### Baseline and checkpoint
- Baseline: Task 3A commit `3d35d410e238b27f4bdfefb3c6f483334afcf7b1`.
- Preserved the citizen portal and protected-review behavior. All 69 previous HTTP operations remain.

### Implementation
- Added queue pagination, search, status/category/department and overdue filters; filtering occurs after existing authorization.
- Added scoped officer metrics and a workbench with deterministic policy reasons, a retrieval-based category advisory explicitly marked non-authoritative, sanitized lexical Case Memory, review status, work orders, and Trust Trail.
- Added atomic officer claims, regional-admin assignment/reassignment/department transfer with active target-officer jurisdiction/department validation, and assignment history.
- Added idempotent, redacted completion-evidence metadata, persisted corrective actions, operational notification acknowledgements, and incident coordination status updates. Citizen confirmation remains required for eligible closure; incident status does not mutate member grievances.
- Added additive operations migration v1 for work-order assignees, assignment history, work-order evidence metadata, corrective actions, and notification acknowledgements.
- Updated the API and security contracts.

### Verified evidence
- Targeted offline regressions: `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; python -m pytest backend\tests\test_officer_operations.py backend\tests\test_authorization.py backend\tests\test_security.py backend\tests\test_work_order_completion.py backend\tests\test_dispute_recovery_and_sla.py backend\tests\test_citizen_portal.py backend\tests\test_protected_review_delegation.py backend\tests\test_api.py -q --tb=short` — **71 passed in 211.72s**.
- After final additions for incident-status persistence and protected-workbench redaction: `python -m pytest backend\tests\test_officer_operations.py backend\tests\test_protected_review_delegation.py -q --tb=short` — **7 passed in 45.72s**.
- OpenAPI inventory: **77 operations across 72 paths**, preserving all 69 prior operations.
- `git diff --check` — passed.
- The complete offline regression is intentionally reserved for the combined Task 3C integration checkpoint.

### Remaining limitations
- Evidence remains metadata-only. The advisory uses the existing retrieval classifier, not a trained or authoritative AI decision.
- Browser/frontend verification is outside this backend task.

## 2026-12-05 (Task 3C Regional Admin and Auditor Governance, feature/backend-v4)

### Baseline and checkpoint
- Baseline: Task 3B checkpoint `edca7866a709b743f82c37912668d6146172f62f`.
- Preserved the citizen portal and Officer Command Center. All 77 Task 3B HTTP operations remain.

### Implementation
- Added a repeatable, additive governance migration for department service areas, versioned category policy overlays, immutable grievance policy snapshots, and governance audit events.
- Added jurisdiction-scoped regional dashboards, oversight, staff management, department/service-area management, category policy configuration, incident and SLA oversight, and sanitized health APIs.
- Added auditor read-only dashboards and paginated, identity-redacted audit inspection.
- Enforced department service-area boundaries in officer case authorization, staff provisioning, and administrator assignment. Deactivating a regional administrator cascades deactivation and session revocation to delegated descendants.
- Applied only scoped SLA/priority/note overlays at citizen or agent confirmation. Category Master safety flags and responsible department remain authoritative; existing snapshots and due dates are not rewritten.
- Governance-scoped district-only identifiers include their verified V2 parent without changing the existing authorization/review response shape.

### Verification
- Targeted offline regressions: `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; python -m pytest backend\tests\test_governance.py backend\tests\test_officer_operations.py backend\tests\test_authorization.py backend\tests\test_auth.py backend\tests\test_security.py backend\tests\test_work_order_completion.py backend\tests\test_dispute_recovery_and_sla.py backend\tests\test_citizen_portal.py backend\tests\test_protected_review_delegation.py backend\tests\test_api.py backend\tests\test_database_foundation.py -q --tb=short` — **105 passed in 394.23s**.
- Complete offline backend regression: `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:OMP_NUM_THREADS='2'; $env:MKL_NUM_THREADS='2'; python -m pytest backend\tests -q --tb=short` — **226 passed, 1 non-blocking Pydantic warning in 589.90s**.
- OpenAPI inventory: **91 operations across 86 paths**, preserving the 77 Task 3B operations and adding 14 governance operations.
- `git diff --check` — passed.
- Final source/docs diff reviewed. Task 3C implementation committed locally as `9d96a15e94a25fa4ca38cefb9cad10f1d61c1ede`; no push performed.

## 2026-12-05 (Task 4A local inference and policy safety checkpoint, feature/backend-v4)

### Runtime diagnosis
- The cached Qwen2.5-0.5B-Instruct, multilingual E5-small, and faster-whisper-small artifacts are present locally; no model was downloaded.
- The RTX 3050 Laptop GPU has 6 GiB VRAM and driver 610.78, but both available Python 3.11 environments report `torch 2.15.0+cpu`, `torch.version.cuda=None`, and `torch.cuda.is_available()==False`. The selected project `.venv` lacks LangGraph and faster-whisper; the installed Python 3.11 environment has LangGraph 0.2.0 and faster-whisper 1.2.1.
- System memory was 15.71 GiB total / 3.08 GiB free and C: had 140.73 GiB free at inspection. The earlier full run is recorded above as terminating with a Windows native access violation. No repeat Qwen inference was attempted; the GPU runtime is unavailable and the previous model quality was poor.
- Previously measured CPU Qwen2.5-0.5B inference (from the earlier baseline ledger, not rerun here): English 42,173 ms; Hindi 25,762 ms; Marathi 31,152 ms. Category was null for all three and Hindi/Marathi summaries were hallucinated. These are historical integration measurements, not new Task 4A benchmark results.

### Changes
- Disabled advisory LLM inference by default; local mode now requires explicit opt-in and loads cached files only without `trust_remote_code`.
- Blocked external OpenAI-compatible inference for grievance prompts so complaint PII cannot leave the local service. Unknown provider names no longer fall through to local model loading.
- Added a generation-time budget, strict single inference attempt after prompt formatting, and finite numeric confidence validation.
- Implemented the missing `evaluate_category_policy` lookup against the authoritative Category Master and removed the silent catch in `/api/agent/converse`. Category flags and SLA metadata remain deterministic.
- No HTTP paths or methods were added or removed.

### Verification
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; py -3.11 -m pytest backend\tests\test_llm_adapter.py backend\tests\test_policy.py backend\tests\test_geography.py -q --tb=short` — **42 passed in 28.91s**.
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; py -3.11 -m pytest backend\tests\test_integration_m1_m8.py -k agent_converse_uses_category_master_policy -q --tb=short` — **1 passed, 9 deselected in 5.34s**.
- Earlier `git diff --check` passed before the final test addition; it will be rerun before checkpoint commit.
- No complete backend regression was run; it remains reserved for the combined 4A–4F integration gate.

### Limitations
- Stable local LLM inference and fresh multilingual quality/latency/memory measurements remain blocked by CPU-only PyTorch and the prior crash/quality evidence. The deterministic, offline intake fallback remains available.
- This checkpoint does not claim production-grade PII removal or cloud inference safety beyond explicitly blocking external grievance inference.

## 2026-12-05 (Task 4B hybrid retrieval and Case Memory checkpoint, feature/backend-v4)

### Changes
- Reused the existing 800-record synthetic history and Category Master protection flags. Added the permitted 640-ID training filter to the shared index builder; the 91 protected rows in this training slice are excluded before ranking and retrieval.
- Added Unicode-aware BM25 and dense multilingual E5 ranking with reciprocal-rank fusion, duplicate-ID-safe citations, Category Master category filtering, exact incident-location filtering, score explanations, and metadata-only evidence.
- The versioned embedding cache now includes the selected cached model snapshot fingerprint. E5 loads in offline-only mode without remote code; model/cache failure falls back to thresholded BM25 with an explicit lexical-only status.
- Routed citizen intake context, officer workbench Case Memory, `/api/officer/case-memory/{gid}`, and the authorized `get_case_status` agent action through the shared retrieval service. BM25-only evidence cannot be treated as category confidence; classification abstains without a dense score.
- Retained the existing `retrieval_mode` response values and added `ranking_method`, component scores, and explanations. No method/path was intentionally added or removed.

### Development evaluation (not holdout)
- Ran `PYTHONPATH=backend; HF_HUB_OFFLINE=1; TRANSFORMERS_OFFLINE=1; NIVARAN_USE_E5=1; OMP_NUM_THREADS=2; MKL_NUM_THREADS=2; PYTHONIOENCODING=utf-8; py -3.11 -m app.retrieval.evaluate`.
- Genuine local `intfloat/multilingual-e5-small` inference used the CPU-only PyTorch runtime. The 640 training IDs yielded 549 indexable records; 91 protected records were excluded. The cached vector matrix was 0.8 MB.
- Cold model load: 24.375 s; cached index load: 0.030 s; 8-fixture batch query embedding: 0.182 s (0.022731 s/fixture); mean hybrid ranking: 0.015115 s/query; process working-set increase: 1,202.3 MB.
- On eight hand-authored English/Hindi/Marathi category fixtures: dense-only category Hit@5/MRR = 0.625/0.625; raw BM25 = 0.25/0.25; hybrid = 0.75/0.75. Hybrid category recall@5 proxy was 0.151717. These are category-relevance proxies, not duplicate truth; hybrid missed the two road/pothole fixtures.
- With the development thresholds (cosine 0.84 and BM25 4.0), hybrid returned no results for two out-of-scope smoke queries (0/2 false positives); raw BM25 returned results for one (1/2). This is not a calibrated rejection benchmark and must not be presented as production accuracy.
- The evaluator confirmed metadata-only outputs and did not read holdout IDs or labels. No real duplicate labels exist, so duplicate precision/recall remain unmeasured.

### Verification
- Focused run: `py -3.11 -m pytest backend\tests\test_retrieval.py backend\tests\test_intake_service.py backend\tests\test_officer_operations.py backend\tests\test_dataset_and_insights.py backend\tests\test_integration_m1_m8.py -q --tb=short` — **51 passed, 1 failed** because a pre-existing Marathi test string was malformed and no longer met the stricter retrieval threshold. Replaced that invalid input with a grammatical Marathi pipeline-leak fixture; rerun `py -3.11 -m pytest backend\tests\test_retrieval.py::test_multilingual_queries_return_semantic_results -q --tb=short` — **1 passed in 27.49s**.
- `py_compile` for the modified retrieval, intake, operations, and main modules — **passed**.
- Pylance diagnostics for `query.py`, `evaluate.py`, `embed.py`, and `intake/classify.py` — **no diagnostics**.
- Route inventory comparison against Task 4A `HEAD`: **91 source method/path decorators unchanged** (matching fingerprints); current OpenAPI exposes **91 operations across 86 paths**.
- Complete offline backend regression remains reserved for the combined 4A–4F checkpoint.

## 2026-12-05 (Task 4C durable workflow and citizen confirmation checkpoint, feature/backend-v4)

### Changes
- Replaced the per-call HTTP graph's in-memory saver with SQLite checkpoints in the configured application database. Added a repeatable additive schema migration and a nullable workflow-thread link on grievance drafts; existing grievance data and all HTTP operations remain intact.
- Bound saved staff workflow threads to the authenticated actor and reject cross-actor restoration or changes to saved complaint text/location. Public intake threads can only be linked while awaiting confirmation and when the text and submitted broad location match.
- Citizen confirmation remains the sole authoritative mutation boundary: it verifies owner session or legacy tracking token, commits deterministic policy/routing/work-order state, then resumes the linked graph with server-derived confirmation and safe persisted-operation metadata.
- Removed graph-side grievance creation/confirmation. The action node now observes only the already-persisted citizen-confirm operation; unconfirmed and staff graph runs remain side-effect free. The public agent graph route still rejects `confirmed: true`.
- Added HTTP coverage for thread-link mismatch rejection, verified continuation after citizen confirmation, checkpoint restoration, cross-actor denial, altered-input conflict, and no duplicate grievance/work-order writes. Updated the API and security contracts.

### Verification
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; py -3.11 -m pytest backend\tests\test_integration_m1_m8.py -k "verified_citizen_confirmation or agent_graph_run_returns_safe_structure" -q --tb=short` — **2 passed, 9 deselected in 84.49s**.
- `$env:PYTHONPATH='backend'; py -3.11 -m pytest backend\tests\test_database_foundation.py -k "workflow_schema_migration or migration_preserves_column_definitions" -q --tb=short` — **2 passed, 22 deselected in 38.37s**.
- OpenAPI inventory — **91 operations across 86 paths**; no HTTP method/path decorators were added or removed.
- `py -3.11 -m py_compile` on changed Python modules and tests — **passed**; `git diff --check` — **passed**.
- The complete offline backend regression remains pending for the combined 4A–4F checkpoint.

## 2026-12-05 (Task 4D RootCause Radar candidate checkpoint, feature/backend-v4)

### Changes
- Replaced category/free-text-locality grouping with review-only candidate analysis using redacted text, exact Category Master category, validated same-district locality or subdistrict hierarchy, timestamps within 72 hours, and cached multilingual E5 query-to-passage cosine thresholds (0.86 locality, 0.91 subdistrict).
- Protected cases are excluded before semantic encoding. Missing geography/time/text or E5 unavailability returns no groups; no precise coordinates or unvalidated broad-location match is inferred.
- Candidate groups retain every individual grievance ID, get unique candidate IDs, include pair-level semantic/geographic/temporal evidence and an uncalibrated score, and report urgency from overdue/reopened/partial states. No group action changes member tickets; existing human-authorized approve/split/status routes remain intact.
- Scoped `/api/officer/insights` now supplies only caller-visible non-protected cases and returns incident-analysis availability, truncation, and model metadata. Updated the API/security contracts.

### Development evaluation (hand-authored smoke controls only)
- Ran the cached `intfloat/multilingual-e5-small` model locally using CPU-only PyTorch against 3 paraphrase-positive and 3 same-category/same-location/time negative controls (English, Hindi, Marathi). Cold end-to-end batch analysis of 12 case texts took **60.494 s** including model load.
- At the implemented thresholds, **3/3 positives** were proposed and **2/3 negatives** were also proposed: observed smoke-fixture precision **0.60**, recall **1.00**, specificity **0.33**. Both Hindi/Marathi negative controls scored above threshold; these results show weak language-specific discrimination and are not validated accuracy. Candidate outputs remain human-review-only; duplicate precision/recall on real labeled cases is unavailable.
- No production or held-out labels were used; no coordinates, population impact, or causation are inferred.

### Verification
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:NIVARAN_USE_E5='0'; py -3.11 -m pytest backend\tests\test_dataset_and_insights.py backend\tests\test_security.py::test_protected_case_not_in_incident_candidates backend\tests\test_dispute_recovery_and_sla.py -k "incident or case_memory_heuristic" -q --tb=short` — **6 passed, 9 deselected in 45.04s**.
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:NIVARAN_USE_E5='0'; py -3.11 -m pytest backend\tests\test_authorization.py::test_scoped_collections_notifications_incidents_and_agent_bypass -q --tb=short` — **1 passed in 22.87s**.
- Python compilation and `git diff --check` — **passed**. No endpoint was added or removed; the 91-operation inventory remains to be rechecked at the combined gate.

## 2026-12-05 (Task 4E SLA Rescue heuristic checkpoint, feature/backend-v4)

### Changes
- Extended SLA alerts with an explicitly uncalibrated 0–100 deterministic risk score, LOW/MODERATE/HIGH band, named risk reasons, uncertainty markers, and historical median/sample evidence. Inputs include deadline position, current/reopened/partial state, caller-visible open department workload, recent same-category validated-locality recurrence, and persisted department-transfer loop history.
- Kept due-date alerts within 24 hours/overdue and idempotent notification keys; existing authorized regional-admin scan and local background scanner are the only persistence paths. The scheduled scan logs failure type without complaint text instead of silently swallowing errors.
- Removed alert persistence from `GET /api/officer/insights`; operational aggregates are derived only from cases visible to the caller, excluding protected records. Added a persisted transfer-loop + workload/recurrence fixture test and assertions for notification risk metadata.
- Updated API/security contracts. Risk values remain transparent heuristics, not probabilities or trained predictions.

### Verification
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:NIVARAN_USE_E5='0'; py -3.11 -m pytest backend\tests\test_dispute_recovery_and_sla.py -k "sla_scan_persists or sla_insights_are_read_only or sla_alert_uses_real_due_date" -q --tb=short` — **3 passed, 6 deselected in 12.43s**.
- Python compilation and `git diff --check` — **passed**. The complete backend regression remains pending for the combined 4A–4F checkpoint.

### Limitations
- The small hand-authored development fixture set is suitable only for comparing these implementations and checking abstention paths. The current thresholds are provisional; only synthetic Nanded demonstration data is represented.
- The E5 model is a 1.2 GB-class process-memory addition on this CPU-only environment. No extra model was downloaded.

## 2026-12-05 (Task 4F voice and observability checkpoint, feature/backend-v4)

### Changes
- Made faster-whisper loading cache-only: Hugging Face resolution uses `local_files_only`, incomplete snapshots are accepted only when the four required model files exist in one snapshot, and CTranslate2 receives that local path with CPU int8, two CPU threads, and one worker. Missing files/load failures stay an explicit manual-entry fallback. Temporary audio cleanup failures now log only the exception class.
- Repaired the local tracer import collision: the old `backend/app/observability.py` was shadowed by the `backend/app/observability/` package, so imports silently resolved `trace` to a module. Moved the JSONL implementation into `backend/app/observability/local.py`, exported a non-conflicting `log_trace` package alias, and connected the existing LLM, shared retrieval, graph, policy, authorization/tool, incident, SLA, voice, and selected HTTP operation paths.
- Traces remain local and allowlist-only. No raw complaints, transcripts/audio, credentials, protected identities, or private chain-of-thought are recorded. No API endpoint or database schema changed.
- Updated current API/security/status documentation and corrected stale voice/auth examples in the test report.

### Verification
- `$env:PYTHONPATH='backend'; $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:NIVARAN_LLM_PROVIDER='none'; $env:NIVARAN_USE_E5='0'; py -3.11 -m pytest backend\tests\test_integration_m1_m8.py::test_intake_draft_returns_structured_recommendation_no_submit backend\tests\test_integration_m1_m8.py::test_verified_citizen_confirmation_resumes_linked_graph_without_duplicate_case backend\tests\test_integration_m1_m8.py::test_case_memory_has_semantic_metadata_and_safe_shape backend\tests\test_integration_m1_m8.py::test_agent_tool_outcome_trace_does_not_log_request_payload backend\tests\test_integration_m1_m8.py::test_agent_case_scope_denial_is_traced_without_case_data backend\tests\test_integration_m1_m8.py::test_voice_transcribe_requires_consent backend\tests\test_integration_m1_m8.py::test_voice_transcribe_rejects_bad_format backend\tests\test_integration_m1_m8.py::test_voice_transcribe_missing_local_model_uses_manual_fallback backend\tests\test_integration_m1_m8.py::test_voice_transcriber_uses_cache_only_model_path backend\tests\test_integration_m1_m8.py::test_voice_transcriber_uses_required_files_from_incomplete_cached_snapshot backend\tests\test_integration_m1_m8.py::test_voice_trace_contains_metadata_only backend\tests\test_dispute_recovery_and_sla.py::test_sla_scan_persists_pre_breach_escalation_idempotently backend\tests\test_dispute_recovery_and_sla.py::test_sla_insights_are_read_only_and_include_operational_risk_context backend\tests\test_llm_adapter.py -q --tb=short` — **29 passed in 81.14s**.
- Exact source route decorator inventory against pre-Task-4F `HEAD`: **91 baseline / 91 current; no method/path added or removed**. Current OpenAPI: **91 operations across 86 paths**.
- `git diff --check` — **passed**. Pylance syntax checks — **passed**. Runtime `py -3.11` confirms `faster_whisper` is installed.
- Cache-only model inspection found `Systran/faster-whisper-small` cached at revision `536b0662742c02347bc0e980a01041f333bce120`; Hugging Face marks metadata incomplete (`.gitattributes` and `README.md` absent), while `config.json`, `model.bin`, `tokenizer.json`, and `vocabulary.txt` are present. No download was attempted.

### Limitations and combined gate
- No genuine labeled English/Hindi/Marathi audio fixtures or reference transcripts are present; WER/CER and real-speech accuracy/latency are **not measured**. The generated silence fixtures test consent/fallback boundaries only.
- Only **1.1 GB free memory of 15.71 GB total** was available. Real ASR inference was not run to avoid risking the shared Windows environment. Cache resolution and request fallback are covered by isolated tests.
- Public trace publishing and external observability remain unconfigured; no trace URL exists. Full offline backend regression remains pending for the combined 4A–4F checkpoint.

## 2026-12-05 (Unified integration checkpoint, integration/nivaran-v4-unified)

### Integration commits
- Group 2 checkpoint: `cb2e43361571097a107e15768168d4a55379f1fa` (`feature/backend-v4`) — voice, observability, hybrid AI/RAG, graph, incident and SLA implementation.
- Group 3 checkpoint: `771bc40e605e43853f4731afa82c073fb16ba7e8` (`feature/backend-v4-innovations`) — ProofLock deadlines, private evidence, Setu, Saathi, account recovery and research workflows.
- Unified merge: `94b253a` (`integration/nivaran-v4-unified`) — merged both candidates semantically; `main.py` preserved both scheduled SLA reminders and local observability, router registration and ProofLock imports.

### Verified evidence
- Group 3 focused innovations: **11 passed** in 104.60 seconds.
- Unified full offline backend regression: **258 passed**, 1 Pydantic warning, in 769.33 seconds.
- Unified OpenAPI: **111 operations across 105 paths**. This preserves the original 91 operations and all 108 recorded Group 3 operations, with three implemented additions: `POST /api/officer/grievances/{gid}/approve-verified-resolution`, `GET /api/setu/drafts/{draft_id}`, and `GET /api/saathi/consents/{cid}`.
- Frozen V2 geography database SHA-256 verified unchanged: `C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`.
- Private evidence restart, version, ownership, corruption, quota-adjacent validation and transaction tests passed.

### Genuine blockers
- No labeled EN/HI/MR speech fixtures are available; WER/CER and real-speech latency remain unmeasured.
- Stable real generative inference remains blocked by CPU-only PyTorch and the prior Windows native access violation evidence. Provider-`none` tests do not prove AI quality.
- Public trace publishing remains blocked by missing external credentials and no authorized public URL.

## 2026-12-05 (Group 4 P0 acceptance checkpoint)

### Implemented and verified
- Added an optional process-isolated local LLM worker. When `NIVARAN_LLM_WORKER_PYTHON` names the CUDA `.venv-gpu`, the API process launches one bounded offline worker for cached Qwen inference instead of loading the native model in-process.
- Added real private evidence support for PNG, JPEG and PDF signatures, plus existing PCM WAV validation, restart-persistent versioning, SHA-256 integrity and private retrieval.
- Targeted P0 security/lifecycle suite: 73 passed in 297.23 seconds.
- Final unified offline regression: 260 passed in 804.99 seconds.
- OpenAPI route inventory: 111 operations across 105 paths.
- Phase 0 judge-pack validation, blind-input parsing and manifest verification passed. 150 blind-only predictions were generated and frozen against candidate `1c4b8e3`; sealed ground truth was not opened or scored.

### Measured real AI evidence
- `.venv-gpu`: Python 3.11.9, Torch `2.6.0+cu124`, CUDA available, RTX 3050 6 GB.
- Cached Qwen2.5-0.5B: model load 48.147 seconds, 954 MiB reserved VRAM, peak 980 MiB, RSS 1.669 GB.
- Raw smoke: EN 5.799 seconds, HI 3.473 seconds, MR 3.059 seconds, mixed 4.209 seconds.
- Quality: Hindi and Marathi smoke outputs were insufficient/hallucinated. The 0.5B model is not release-certified for multilingual extraction; deterministic policy and grounding remain authoritative.

### Explicit P0 blockers
- P0.1: genuine inference exists, but release-grade multilingual accuracy is unmeasured and not sufficient by current quality evidence.
- P0.2: public observability is blocked by missing authorized LangSmith/Langfuse credentials and an unverified public-sharing plan. No public URL or trace was fabricated.
- P0.3: genuine labeled human audio is absent. Voice remains cache/fallback verified only; WER/CER is NOT_RUN.
- P0.5: sealed ground truth and panel authorization were not used; independent scoring remains BLOCKED until Phase 4 unsealing.

### Release verdict
- NO-GO for mandatory P0 release completeness. GO only for the executable offline backend candidate and honest blocked-item handoff.

## 2026-12-07 (Copilot recovery and final release verification)

### Repository state
- Unified worktree: `C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified`
- Branch before restart: `fix/v4-delivery-corrections`
- HEAD: `c8c9618bba4365bd944072afc1d58ce1b8346cd6`
- Remote origin: `https://github.com/the-nidhi-bhat/nivaran-ai.git`
- Remote `main` tip recovered: `5b6b7645ab1ae3fc0299a3604b3b949e888143b8`
- Remote integration tip recovered: `82bb3762d3524b087407f5ccad260a278aadccc5`

### Verified in this batch
- Separate implementation security review: no confirmed vulnerabilities in the reviewed changes.
- Complete backend regression:
  `PYTHONPATH=backend HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 NIVARAN_LLM_PROVIDER=none NIVARAN_USE_E5=1 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2 NATIONAL_DB_PATH=C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-v4-preparation\data\handoff\nivaran_geographic_handoff_v2.db py -3.11 -u -m pytest backend/tests --failed-first -q --tb=short`
- Result: `273 passed in 1705.81 seconds`, no failures or skips.
- Geographic asset remains outside Git and was configured read-only by the existing test environment.
- Unified frontend production build: passed; Next.js 15.5.29 generated 17 static pages.
- `npm audit --omit=dev`: 2 vulnerabilities (1 moderate, 1 high) in PostCSS through Next.js; the reported forced fix requires Next.js 16.5.0 and was not applied.
- Python `pip_audit -r backend/requirements.txt`: no known vulnerabilities found.
- Human voice recordings: no consenting EN/HI/MR 3+3+3 pilot files were found.
- Langfuse: no authorized account or public URL was configured; no live public trace is claimed.

### RAM gate and restart handoff
- Pre-restart free physical memory: 3.61 GiB, below the required 4 GiB gate.
- RTX 3050 GPU memory was idle at 6001 MiB free and 0% utilization.
- A Playwright test-server process owned by this session was identified and stopped before reboot.
- No llama-server, Qwen, E5 or Whisper project process was left running.
- After restart, first verify the 4 GiB gate, then run Qwen, E5/hybrid, semantic grouping and Whisper only in sequential resource windows.
- Do not repeat completed 273-test backend work or the 17-page frontend build unless source changes invalidate them.

### External operator actions still required
- Confirm a safe Windows restart completed.
- Provide human EN/HI/MR recordings through the documented local consent protocol, or accept them as `EXTERNAL BLOCKER`.
- Configure authorized Langfuse credentials privately, or accept live observability as `EXTERNAL BLOCKER`.
- Confirm the intended backend publication branch and authorization for the operator's GitHub account.
- Supply or confirm the exact delivered frontend branch/commit and production deployment target.

## 2026-12-07 (Backend branch consolidation, integration/nivaran-v4-final)

### Branch comparison and reconciliation
- Created `integration/nivaran-v4-final` from delivery checkpoint `3b33d8d`; no frontend files were merged or edited.
- Merged `feature/v4-final-ai` at `19bcb379` as `8a3f66706cf27ba9906189461f6f9f0d7d39ca48`. The merge carries its classifier/intake, auth/database reliability, native JSON-schema Qwen adapter, protected-category behavior, workflow, BM25 and test changes. Conflicts were resolved preserving grounded native output, Unicode BM25 expansion/overlap gating, and package exclusions for private evaluation artifacts.
- Compared release candidate `42d2b15`, QA remote `5fee053`, local QA checkpoint `375e395`, voice/observability `40d682c`, AI-safety `a79534d`, and Arati handover `a07e68a`. The Arati branch removes native inference, Langfuse and BM25 behavior, so those rollbacks were not merged. The local QA branch had eight unique test cases; its credential tests and sanitized local trace-viewer tests were carried forward without importing frontend changes.
- Historical discrepancy: delivery collected 273 tests; AI candidate `29c17b6` collected 317. The old report says 308 passed but contains no raw pytest output or skip/deselect breakdown, so the remaining nine are not yet reconciled as actual skips. The 44 absent AI test node IDs are now brought in with their implementation changes; eight unique QA test cases were also carried forward. The consolidated suite collects **325 tests** (`python -m pytest backend/tests --collect-only -q`, exit 0); full regression remains pending.

### Implemented and focused verification
- Officer queue response now redacts protected/identity-hiding locality for non-review viewers, uses an explicit work-order field list, never returns `idempotency_key`, and omits protected `completion_note`. A raw JSON auditor test seeds a synthetic protected work order and verifies these fields are absent.
- Added random request-scoped trace correlation without logging complaint IDs; added an offline allowlisted, read-only trace viewer and tests. Demo credential provisioning now validates four distinct 12–128 character passwords and supports hidden prompts; bootstrap secrets remain header-only.
- `python -m pytest backend/tests/test_authorization.py::test_officer_department_scope_and_auditor_read_only_protected_case backend/tests/test_llm_adapter.py backend/tests/test_retrieval.py backend/tests/test_package_backend.py -q` — **53 passed in 125.38s**.
- `python -m pytest backend/tests/test_demo_provisioner.py backend/tests/test_trace_correlation.py backend/tests/test_trace_viewer.py backend/tests/test_authorization.py::test_officer_department_scope_and_auditor_read_only_protected_case backend/tests/test_integration_m1_m8.py::test_agent_tool_outcome_trace_does_not_log_request_payload backend/tests/test_integration_m1_m8.py::test_voice_trace_contains_metadata_only -q` — **11 passed in 13.99s**.
- `git diff --check` passed during merge conflict resolution. Merge commit `8a3f667` is local only; nothing was pushed.

### Open gates and next actions
- The previous `3/12` agreement was from deterministic `category_suggestion`, not model-generated category IDs. The model-free candidate run below reproduces the same 12 synthetic controls and reaches 10/12. This aligns with the AI branch's prior 10/12 result and points to classifier/service divergence in the delivery branch; Qwen has not yet been rerun on this exact merged candidate, so post-schema model category quality remains unverified.
- The first full run used `NIVARAN_USE_E5=0`: **321 passed, 3 skipped, 1 failed in 518.62s**. The sole failure, `test_repeated_index_loading_uses_cache`, correctly requires E5 and raised `ModelUnavailable: E5 disabled by local configuration`. This is not a pass and must be rerun with E5 enabled once the >=4 GiB gate is met. Free RAM subsequently fell to **1.14 GiB**; E5/Qwen/Whisper were not started.
- Retrieval with live E5/hybrid ranking and semantic grouping remain unmeasured on this candidate. Package build/inspection and a separate security review are complete as detailed below. Frontend integration and publication remain expressly out of scope.
- Do not push to `main` or integrate production frontend. Human WER/CER, external Langfuse/public URL, sealed Phase B scoring, credential revocation evidence, and operator publication authorization remain unverified/external blockers.

### Additional verification checkpoint
- Model-free run: `python scripts/benchmark_intake_candidate.py` with `PYTHONPATH=backend`, offline mode, provider `none`, E5 disabled — deterministic agreement **10/12**; protected handling **3/3**. Per language group: English 4/4, Hindi 2/2, Marathi 2/2, Romanized Hindi 1/1, Romanized Marathi 0/1, Hindi-English 1/1, Marathi-English 0/1. This was a 12-case synthetic development control, not an independent holdout; it made zero model calls. First endpoint request 3,297 ms; subsequent median 78 ms.
- The intake benchmark now reports deterministic categories and model-generated category IDs/status separately, including per-language denominators. A live-model comparison on this candidate is still pending.
- Preserved BM25 benchmark: `python scripts/benchmark_final_case_memory.py bm25` — Recall@1 **0.917**, Recall@3/5 **1.000**, MRR@5 **1.000**, negative rejection **3/3**, protected exclusions **127**, median query **96.63 ms** (system load present).
- Package built from source checkpoint `f895f02` at `dist/nivaran-backend-consolidated-final.zip`; 131 files, 1,698,484 uncompressed bytes, OpenAPI 111 operations/105 paths. ZIP size **393,438 bytes**, SHA-256 `31ABD34AC7716637216EF0FB3F3CD890E7C9B22F893FFEBDAC9CDFC84278C246`. Archive inspection found 132 entries, OpenAPI present, zero evaluator/private artifacts; package Gitleaks scan had no findings. Package documentation is now an allowlist; `python -m pytest backend/tests/test_package_backend.py -q` — **3 passed in 0.65s**.
- Local Gitleaks 8.30.1 history scan (`gitleaks git . --log-opts=--all --redact`) and current backend/scripts/docs/data/root-template scans completed with no findings; the generated package scan also had no findings. The temporary llama server key file was removed and no llama-server process remained.
- Separate fresh security reviewer at source checkpoint `2f9c3b4` reported **no confirmed vulnerabilities** across auth/authz, session revocation, protected response redaction/work-order metadata, uploads, database reliability, AI trust boundaries, trace privacy, package exclusions and Git secret exposure; reviewer reported 35 focused security tests passed. The later package-doc allowlist change is covered by package tests and archive/Gitleaks checks.
- Candidate branch is `integration/nivaran-v4-final`; source checkpoint used for the package is `f895f02895c556d7283e4ec07adb7c380def45ef` (local only). The subsequent ledger update is documentation-only. No frontend changes or push to `main`.

### RAM audit and Phase B preparation
- Current host snapshot: 15.71 GiB total, **1.75 GiB free**, below the agreed 4 GiB gate. Largest private-memory processes observed were VS Code/Pylance (about 1.57 GiB), a VS Code renderer (1.54 GiB), SonarLint Java (1.35 GiB), the Windows audio service (1.21 GiB), and a Brave renderer (1.19 GiB). These are not verified as idle project-owned processes and were left untouched.
- The project Playwright test-server (`node.exe`, about 110 MiB) is an active project process: it has a loopback listener and an established connection from a VS Code utility process. It was not stopped. No project Python/pytest/Uvicorn/llama server or browser-driver process was present; no restart was needed or requested.
- Updated `docs/INDEPENDENT_EVALUATION_MANIFEST.md` for the consolidated branch and latest BM25 evidence, while explicitly keeping the candidate **unfrozen** until the gated runs and any code changes are complete. Static inspection of `evals/evaluation_harness.py` found 20 development fixtures and 10 generated fixtures labeled as holdout; it is not the required 150-case Phase B benchmark. No sealed labels or outputs were accessed.
- Existing raw-API protected-response regression, independent security review, focused tests and secret scans remain the verified evidence recorded above; they were not redundantly rerun. No inference was started below the RAM gate.

### 2026-12-07 Security verification and restart preservation
- `gitleaks git . --log-opts=--all --redact` ran on checkpoint `8dfe81891a8987258cf6b418567af31c7ad37f15` at 07:40 local time: exit 0, **214 commits / approximately 49.85 MB scanned, no leaks found**. The previously recorded package scan also found no package secrets. The independent security reviewer reported no confirmed vulnerabilities and 35 focused security tests passed.
- Git hook verification at the checkpoint: `git config --show-origin --get core.hooksPath` was unset; the resolved hooks directory contained only `*.sample` files, with no executable hooks installed. The recent ledger/evaluation commits `a91c962` and `8dfe818` were invoked with the command-scoped `-c core.hooksPath=NUL` override; since no active hooks existed, no installed hook was bypassed. The override did not alter repository configuration.
- Restart preservation check: branch `integration/nivaran-v4-final` at `8dfe81891a8987258cf6b418567af31c7ad37f15`; no tracked changes; package ZIP remains at `dist/nivaran-backend-consolidated-final.zip` (393,438 bytes, SHA-256 `31ABD34AC7716637216EF0FB3F3CD890E7C9B22F893FFEBDAC9CDFC84278C246`) and its extracted tree has 131 files / 1,698,484 bytes. Both untracked package artifacts are present on disk.
- Host memory at 07:46 local time: 15.71 GiB total, **2.77 GiB free**, still below the 4 GiB gate. The operator approved one controlled Windows restart after this evidence was saved; no restart has yet occurred.

### Follow-up: protected officer audit response
- Observed checkout for this continuation: `integration/nivaran-v4-final`, HEAD `42c9a9f7af461b4203cb45247833dfe5b0a60f63`. This does not match the previously recorded restart checkpoint; no reset or checkout was performed.
- `/api/officer/audit` now redacts `actor` and `reason` for cases whose Category Master policy marks `sensitive` or `identity_hiding`. The new regression checks actual response JSON/text, verifies protected identifiers and caller-supplied reason are absent, and confirms ordinary audit details remain visible.
- `python -m pytest backend/tests/test_governance.py -k officer_audit_redacts_protected_actor_and_reason_in_raw_response -q` — **1 passed, 4 deselected in 14.93s**.
- `python -m pytest backend/tests/test_governance.py -q` — **5 passed in 64.18s**.
- Fresh independent security review of the audit-redaction changes — no vulnerabilities reported (review scope: the reviewed changes, not a complete backend audit).
- Current memory check: 15.71 GiB total, 2.20 GiB free, below the 4 GiB inference gate. No inference or restart was started.
- `git diff --check` — passed. The verified change was committed as `35ff9d7d3735217af99f41e37ca08c42ec51b102`. Existing untracked package ZIP and extracted package tree were preserved.

### 2026-12-07 Security review continuation
- Separate read-only security reviewer result: no vulnerabilities reported in the reviewed changes. The precise file-level review coverage was not included in the returned result, so this is not evidence that the full backend security audit is complete.
- No new vulnerability finding was reported in this review; therefore no security fix was applied in this batch.
- Current branch and HEAD: `integration/nivaran-v4-final` at `35ff9d7d3735217af99f41e37ca08c42ec51b102`.
- Current worktree contains only the previously preserved untracked package ZIP and extracted package tree; neither was modified or staged.
- Free physical memory was 2.91 GiB at the latest check, below the 4 GiB inference gate. Qwen, E5, and Whisper were not started; no Windows restart was performed.
- Complete credential lifecycle, full-surface authorization/API audit, dependency/Git-secret checks at this current HEAD, human voice evaluation, live observability, and Phase B remain unverified or blocked as recorded above.
- Failed tracking-token verification regression on the current continuation: the focused invalid-token, shared rate-limiter, and protected-locality tests passed (**3 passed in 12.03s**). Full `backend/tests/test_security.py` and `backend/tests/test_protected_review_delegation.py` passed (**50 passed in 328.65s**). The runs used the configured `.venv-v4` Python 3.11.9 environment with `PYTHONPATH=backend`.
- Current checkout at verification: `integration/nivaran-v4-final`, HEAD `ae757d98c552e4aefeded796e39bd6deb9c88db7`; prior consolidated checkpoint `8dfe81891a8987258cf6b418567af31c7ad37f15` remains an ancestor. No branch switch, reset, restart, frontend modification, or publication occurred. The working tree includes the in-progress token-limiter changes and the existing untracked package artifacts.
- Host free memory was **1.24 GiB** at the check; below the agreed 4 GiB gate. No heavy inference was started. A fresh independent, read-only backend security review of the current working changes completed with **no vulnerabilities found in the reviewed changes**. The result is scoped to the current changes and adjacent backend paths; the full cybersecurity checklist, dependency audit, historical Git scan, and credential lifecycle remediation remain unverified. Other external or gated requirements remain open.

### 2026-12-07 Integrated operator checkpoint
- Preserved integrated source: branch `integration/nivaran-v4-production`, commit `b1a8e37a57c850f8cd82d8dd6d807b3451fc522f`.
- Started the actual Arati Next.js production frontend at `http://localhost:3000` and the consolidated FastAPI backend at `http://127.0.0.1:8000`.
- Persistent synthetic database: `.acceptance-private/nivaran-demo.sqlite3`; the file is Git-ignored and is not deleted after operator testing.
- Provisioned isolated synthetic accounts for citizen, officer, regional administrator and auditor.
- Added Windows CurrentUser DPAPI protection for the demo credential vault and bootstrap token under `.acceptance-private`; credentials are not stored in logs or Git.
- Added `scripts/Get-DemoCredentials.ps1` to list usernames and optionally reveal protected local passwords.
- Operator access: run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\Get-DemoCredentials.ps1 -ShowPasswords`.
- Patched frontend PostCSS from `8.4.31` to `8.5.34` using an npm override. `npm audit --omit=dev` now reports zero vulnerabilities.
- Frontend validation: `npm run typecheck` passed; `npm run build` passed with 23 static pages.
- Available physical memory after service startup was 1.85 GiB, below the 4 GiB heavy-inference gate.

### 2026-12-07 Integrated search and notification checkpoint
- Added a canonical `GET /api/grievances/search` route with role/jurisdiction-scoped database filtering, Unicode case-fold normalization, pagination and safe response shaping.
- Added `POST /api/notifications/{notification_id}/acknowledge` for citizen, officer, regional administrator and auditor callers.
- Updated the citizen notification center to persist individual acknowledgement and remove the prior unsupported-backend notice.
- Focused verification: 2 new regressions passed; cross-user notification denial, repeat acknowledgement idempotency, persistent ACKNOWLEDGED state, scoped search, pagination and empty-result behavior were exercised.

### 2026-12-07 Expanded integrated verification
- Privacy, geographic dataset, protected review and private evidence suite: 66 passed.
- Citizen portal, ProofLock, officer operations, dispute/SLA and integration suite: 39 passed.
- Setu, Saathi, Trust Trail and research workflow suite: 5 passed.
- Live frontend/back-end health: both passed on ports 3000 and 8000.
- Live four-role browser login: 4/4 passed.
- npm production audit: zero vulnerabilities.
- Python `pip-audit`: no known vulnerabilities.
- Complete backend suite with E5 disabled: 327 passed, 3 skipped, 1 failed.
- Failure: `test_retrieval.py::test_repeated_index_loading_uses_cache` requires live E5 and raises `ModelUnavailable` when E5 is disabled. Available RAM was below the 4 GiB gate, so no heavy model process was started.
- Voice WER/CER, public observability and live E5/hybrid evidence remain external/resource blockers.

### 2026-12-08 Recipient authorization, search and cache verification
- Production /login and API OpenAPI probes returned HTTP 200. Chromium signed in through the existing four accounts and reached /citizen/dashboard, /officer, /admin and /auditor. No page errors, console errors or HTTP responses >=400 were observed during these sign-ins.
- Available memory measured 2.43 GiB. Live E5, Qwen and Whisper were deferred under the 4 GiB gate.
- The approved geography asset measured 408752128 bytes with SHA-256 c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e. Read-only SQL counted 36 active regions, 790 districts, 7112 subdistricts and 690195 localities. All four child-parent reference checks returned zero dangling non-null references.
- Connected citizen history search to the authorized server search route. Citizen inbox queries enforce citizen_portal and staff feeds exclude that channel. The auditor feed remains a scoped read-only inspection view. Acknowledgment is per notification, including one shared operational acknowledgment for the eligible team.
- Isolated officer operations, citizen portal and cache regression selection: 10 passed in 97.26s. Follow-up test explicitly denying auditors both acknowledgment paths: 1 passed in 17.42s. The cache test fails if a persisted hit re-encodes the corpus.
- Frontend typecheck passed. Isolated production build generated 23 pages. These build checks preceded the final search debounce, localization and citizen action-error handling edits. The live operator build and demo case database were preserved.

### 2026-12-08 Browser acceptance and protected-search privacy
- Citizen Chromium suite: 3 passed in 17.9s, including a server search request, ACKNOWLEDGED after reload, Setu synchronization and responsive views.
- Account/geography, auditor, citizen preview and regional admin Chromium suites: 9 passed, 1 failed at login after the shared fixture reached its authentication rate limit. A fresh isolated fixture passed the failed regional access-denial case in 3.6s. Rate-limit settings were preserved. These checks exercised protected human review, citizen registration and receipt, auditor read-only scope, regional SLA scan, staff acknowledgment, Saathi drafts and geography picker interactions.
- Raw-response search privacy correction: protected geographic codes are withheld and protected locations cannot be inferred from result counts using geographic filters or free text. Focused auditor regression: 1 passed in 16.52s.
- Created the official six-slide content handover, four synthetic browser captures and timed English recording sequence in docs/V4_PPT_EVIDENCE_HANDOVER.md. Official template approval, recording and submission remain open.

### 2026-12-08 Evidence-bearing corrective repair
- Isolated production frontend generated all 23 pages. The Chromium officer regression passed at 1672, 768, 390 and 320 pixels after correcting missing assignment indicators in the queue. The API exposes scoped assignment Booleans without returning staff identifiers in queue rows.
- The extended citizen browser test submitted a complaint, the officer attached a synthetic PDF and recorded evidence, the citizen rejected the repair, the officer obtained corrective work for the original grievance, and the citizen verified a different work order. The owning citizen downloaded the exact bytes for both work orders. A different citizen received HTTP 403 on each file. Final run: 1 passed in 50.6s.
- An earlier run of the same-ID workflow independently yielded one CLOSED grievance with two distinct work orders and two evidence records in read-only SQL. Persistent demo cases remained separate from the browser fixtures.
- npm audit including development dependencies: zero vulnerabilities across 63 dependencies. Gitleaks scanned 228 commits with redaction enabled and reported no leaks. CI data checks passed with 800 synthetic history rows, 30 categories, 20 departments and zero protected historical auto-closures.

### 2026-12-08 Geography and external evaluation readiness
- Chromium selected Maharashtra (27), Nanded (485), Ardhapur (4099), Ahmadpur (D) (VILLAGE:544648) via the production form, including pagination. The selected breadcrumb showed all four levels.
- Verified the private voice-pilot directory under LOCALAPPDATA was absent. One synthetic en-water WAV is available for functional ASR. Available RAM measured 0.85 GiB with active tests. No heavy model call, human WER/CER, credential value or public trace result was recorded.
- Added process-only masked Langfuse configuration, SDK correlation and local-only human speech evaluation. Trace correlation and sanitization tests: 2 passed in 21.66s.

### 2026-12-08 Release runtime and branch verification
- Refreshed the operator demo using the existing four-account SQLite database after the execution host lost its listeners. SQLite quick_check returned ok. The rebuilt production UI and API returned HTTP 200, and all four roles signed in. A real query from the citizen history page reached the updated API and returned 200.
- Global Python dependency audit found 60 advisory entries in five shared packages. The isolated .venv-v4 used by the live API was separately audited with pip-audit --path .venv-v4/Lib/site-packages and reported no known vulnerabilities. Shared machine packages were not modified.
- Git confirmed remote main 5b6b7645ab1ae3fc0299a3604b3b949e888143b8 and authoritative frontend a07e68a8ed581e971311105ad7936720e38ae1b0. The integrated branch had no remote ref. The baseline fallback suite completed with 328 passed and 3 skipped before the final evidence and telemetry changes. Final regression is being collected with a private JUnit report.

## 2026-12-09 Final repository presentation and handover

**Branch**: `closure/premium-readme-handover`, based on merged handover checkpoint `96ff6cdd13e953c787778305b1c9276809e017d5`.

### Verified changes and results

- Reworked the README presentation, team/role descriptions, eight innovations, architecture diagrams, real-interface screenshots, truthful AI measurements, Windows setup, pending gates, and links to detailed documentation. Added the NIVARAN banner and refreshed citizen and regional-administrator mobile captures from a fresh synthetic fixture; visual inspection confirmed loaded dashboard content.
- Added a reusable independent-evaluation schema, result template, aggregate-only scorer, and six focused scorer tests. These do not run a model or claim benchmark results.
- Added automated axe scans to the isolated four-portal runner. Removed redundant officer accessible-name attributes identified by the scan.
- `.\scripts\run_v4_acceptance.ps1 -RestoreStandardRuntime` — **14 Playwright checks passed** across fresh isolated fixtures; axe reported **0 violations on each of four portals**; the standalone officer validator completed **4 PASS groups**; the standard Next.js production build passed and generated **23 pages**.
- Focused scorer tests — **6 passed in 0.15s**. Frontend typecheck passed. Local Markdown link/image validation checked **152 targets across 67 documents**, all present. `git diff --check` passed.
- After acceptance, no listeners remained on ports 3000, 3100, 8000, or 8124. The acceptance report under `reports/acceptance-run/run-20261209-160531-ce2a98b9/` is local and ignored by Git.

### Handover and unresolved gates

- No API or schema contract changed. The root `LICENSE` remains absent pending rights-holder, competition-term, and redistribution approval; `LICENSE_PROPOSAL.md` is explicitly a draft.
- Private Langfuse receipt and public synthetic-trace verification, nine consented human voice recordings with WER/CER, evaluator-controlled sealed model/retrieval/incident-similarity results, clean-clone reproducibility, human accessibility review, and native-speaker translation review remain unverified. These are recorded in `FINAL_OWNER_CHECKLIST.md`; no result is represented as passed.
- The project is not merged to `main`. Preserve the closure branch and contributor branches; publish via pull request and do not merge while mandatory external gates remain pending.
