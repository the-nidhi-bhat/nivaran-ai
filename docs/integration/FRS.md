# NIVARAN AI — Functional Requirements Specification (integration sprint)

**Status:** DRAFT — awaiting approval. This document authorizes no source-code change.
**Branch:** `integration/ai-backend-final` (worktree `nivaran-ai-integration`).
**Owner:** Business Analyst. **Implementers:** AI-owned vs backend-owned per §3.

Inputs reviewed: `docs/HANDOFF.md`, `docs/AI_INTEGRATION_HANDOFF.md`,
`docs/SECURITY_AND_TRUST.md`, `docs/API_CONTRACT.md`, `docs/integration/TEST_RESULTS.md`,
`docs/integration/API_CONTRACT_MATRIX.md`, `docs/M4_CONTRACT_GAPS.md`, root `AGENTS.md`,
plus the code and test files cited in §5.

**Trace shorthand:** `BRIEF` = the user's sprint brief (verbatim goals). `HANDOFF` =
`docs/HANDOFF.md`. `AIH` = `docs/AI_INTEGRATION_HANDOFF.md`. `SEC` = `docs/SECURITY_AND_TRUST.md`.
`API` = `docs/API_CONTRACT.md`. `GAPS` = `docs/M4_CONTRACT_GAPS.md`. `MATRIX` =
`docs/integration/API_CONTRACT_MATRIX.md`. `TR` = `docs/integration/TEST_RESULTS.md`.

---

## 1. Scope

1. Integrate the AI service layer (M1–M8) with the real FastAPI backend **in-process**, independent of
   the frontend, and prove it with executable checks.
2. Preserve the existing safety boundaries: deterministic policy, citizen confirmation, human review,
   token authorization, individual grievance identity, no auto-close of protected cases.
3. Satisfy the eight mandated acceptance scenarios (A–H) plus security, observability and delivery criteria.
4. Deliver honest integration documentation (`HANDOFF.md`, `API_CONTRACT_MATRIX.md`, `TEST_RESULTS.md`).

## 2. Non-goals (explicit)

| ID | Not in scope | Reason |
|---|---|---|
| NG-1 | Frontend/browser E2E (React, Next.js, Playwright, visual checks) | BRIEF: integration must be independent of the frontend |
| NG-2 | New product/research features: trained SLA model, hosted vector DB, image evidence, GIS, escalation engine, public trace publishing | BRIEF: no new research-backlog features; `GAPS` marks these as unimplemented contracts |
| NG-3 | Paid APIs, cloud LLM providers, billing accounts, external hosting | BRIEF + `AGENTS.md`: repo must stay usable offline |
| NG-4 | Editing teammate-owned branches or files; merge into `develop`/`main`; force-push; pushing teammate branches | BRIEF Git safety; `HANDOFF` branch ownership |
| NG-5 | Production auth/RBAC, encryption at rest, retention/deletion, real government integrations | `SEC` §"Future deployment prerequisites"; demo key is not production auth |
| NG-6 | External email/WhatsApp/webhook delivery; real PII processing | `AGENTS.md`; dataset is synthetic Nanded demonstration data |
| NG-7 | Multilingual ASR accuracy/WER claims | `AIH` §8: no genuine speech fixtures exist; AC-H covers honest fallback only |
| NG-8 | Notification-outbox idempotency | Known gap: duplicate `POST /api/notifications` writes two rows (`TR`); not one of scenarios A–H |

---

## 3. Ownership and modules

M1–M8 follow `AIH` §1: M1 retrieval, M2 intake, M3 orchestration, M4 backend adapter/action,
M5 root-cause grouping, M6 SLA rescue, M7 trust trail, M8 voice.

- **AI-owned:** `backend/app/{retrieval,intake,agents,analytics,observability,voice}`.
- **Backend-owned:** `backend/app/{main,db,policy}`, `backend/schema.sql`, authz, persistence.
- **Shared:** the contract between them (confirmation authority, trace/audit shape, incident-group and
  dispute state transitions).

Cross-cutting requirements are still labelled with their nearest module and ownership.

---

## 4. Functional requirements

| ID | Module | Owner | Requirement | Trace |
|---|---|---|---|---|
| FR-1 | M1 | AI | `search(query, k)` returns ranked similar cases exposing only `historical_grievance_id`, `category_id`, `score`, `basis` (no raw complaint text); `sensitive`/`identity_hiding` records never enter the general corpus or fallback; `mode=semantic` only when the embedding model produced the scores, else `lexical_fallback`, with `is_semantic_rag` consistent; empty query returns an explicit non-result status. Backend case memory labels itself `LEXICAL_BASELINE_NOT_VECTOR_RAG` and 403s protected cases. | BRIEF (similar-case retrieval; no invented integrations); AIH §1–2; MATRIX |
| FR-2 | M2 | AI | `IntakeService.build_structured_draft(IntakeInput)` returns a **recommendation-only** dict with the stable keys in `AIH` §2; `abstention_reason` from the documented enum; `candidate_confidence` is advisory raw evidence, never presented as calibrated policy probability; no server record, routing or submission is created. | BRIEF (M1–M8; never bypass confirmation); AIH §2 |
| FR-3 | M2 | AI | Protected meaning is enforced independently of model availability: complaint meaning matching a protected Category Master row yields `is_protected=true`, `abstention_reason=SENSITIVE_HUMAN_ONLY`, and an `effective_category_id` equal to that protected category, even when E5 is unavailable or the top semantic pick differs. Complaint text cannot set a category. | BRIEF (policy/human review); SEC #1–3; HANDOFF §M3 |
| FR-4 | M3 | AI | `run_graph(description, confirmation_event=...)` executes the real StateGraph using existing services (no duplicated policy, no direct DB writes) and emits the ordered 8-node audit. Without a caller-supplied **authenticated** event it never reaches the action node and never synthesizes confirmation; unauthenticated events are rejected and recorded as `NO_AUTHENTICATED_CONFIRMATION`; blank/low-confidence input halts for clarification. | BRIEF (never bypass citizen confirmation); AIH §4; HANDOFF §M3 |
| FR-5 | M3/M4 | Backend | A server draft stays `DRAFT` and unrouted until `POST /api/grievances/{gid}/confirm` verifies the citizen token; only then does policy set `ASSIGNED`/`HUMAN_REVIEW`, `due_at`, and create a work order when permitted. Repeat confirmation returns 409. A graph pause is a workflow gate, **not** proof of submission. | BRIEF (normal/sensitive grievance; never bypass confirmation); API; AGENTS |
| FR-6 | M4 | AI | Adapter success is claimed only after HTTP 200 **plus** a matching state read-back; otherwise `READBACK_FAILED`/`READBACK_MISMATCH`/`DENIED`/`NOT_FOUND`/`ALREADY_COMPLETED`/`RETRY_REFUSED`; offline returns `real_call=false`, `success=false`, `BACKEND_UNAVAILABLE_OFFLINE`. `correlation_key` is documented as a trace label, not backend idempotency. | BRIEF (no invented success); AIH §5; HANDOFF §32 |
| FR-7 | M4 | Backend | `/api/agent/run` authenticates the caller (admin key, or a citizen token bound to the target grievance; **no built-in default credential**), returns 400 for unknown actions, and applies each action transactionally with an audit event and policy check. `clear_dispute` requires an existing grievance, an actually open `DISPUTE`, admin authorization, and must not write `CLEAR_DISPUTE` or claim success when no dispute is open. | BRIEF (agent action persistence, citizen dispute, policy authorization); HANDOFF §Samruddhi; TR |
| FR-8 | M5 | AI | `build_candidate_groups()` returns explainable candidates, all `status=REVIEW_REQUIRED`, with `rationale` and `evidence_fields`; `grievance_ids` are existing IDs and `count` matches; no auto-merge, no status mutation, protected cases excluded. | BRIEF (incident grouping); AIH §1; SEC #4 |
| FR-9 | M5 | Backend | Authorized incident-group persistence: create group (403 without key, 409 duplicate), add members (404 unknown group/case, idempotent by composite key), read group with each member's original `grievance_id`, status and category preserved. Grouping never closes or merges a member ticket. | BRIEF (incident grouping); MATRIX; SEC "Community incident group" bullet |
| FR-10 | M6 | AI | `historical_duration_baseline()` is labelled deterministic (`model_trained=false`, `NOT_PREDICTIVE`); `assess_pre_breach(cases, as_of)` returns `OVERDUE`/`DUE_SOON` alerts from the deterministic rule, excludes far-future cases, reports `automatic_actions_taken=0`, and routes protected cases to `HUMAN_REVIEW_ONLY_NO_AUTO_ACTION`. | BRIEF (SLA); AIH §1; SEC #2 |
| FR-11 | M6 | Backend | On confirm, `due_at = confirmed_at + categories.sla_days` is persisted and readable from tracking/queue/insights; `/health` continues to report `sla_model_trained=false`; a simulated clock is explicitly labelled. | BRIEF (SLA); API; TR |
| FR-12 | M7 | AI | `TrustTrail` accepts allowlisted keys only, drops nested objects, caps strings at 80 chars, marks `sanitized=true`/`contains_pii=false`, `verify_sanitized` rejects out-of-allowlist keys, and exports local JSON. An export failure is reported as `trace_saved=false`, never as success. | BRIEF (observability, no PII); SEC #7–8; HANDOFF §32 |
| FR-13 | M7 | Shared | Every AI run carries `thread_id`, `trace_id` and a `corr:` label that appears in the action audit event and sanitized trace; backend audit events record actor, action, time, rule code and redacted reason. No secrets, raw description, PII or hidden chain-of-thought. | BRIEF (correlation IDs); SEC #8; AGENTS |
| FR-14 | M8 | AI | `transcribe(path)` returns `OK`/`EMPTY_AUDIO`/`MODEL_UNAVAILABLE`/`ERROR`; on failure `transcript=""`, `real_call=false`, `MANUAL_FALLBACK` where applicable; `needs_review` always true; `safe_dict()` excludes transcript; `to_intake_input` requires non-empty edited text (`ValueError` otherwise). No accuracy claim without genuine fixtures. | BRIEF (voice honest fallback; no invented transcriptions); AIH §5, §8 |
| FR-15 | M4/M6 (policy) | Backend | Protected cases (`sensitive` or `identity_hiding`) are never auto-closed or auto-rejected. Closure requires completed work order + verified officer completion + citizen `fixed=true` + confidence ≥ 0.85 + `auto_resolution_allowed`; an unresolved dispute blocks closure (`OPEN_DISPUTE`); silence is not consent. **CLOSED means policy closure, not verified repair.** | BRIEF (CLOSED ≠ RESOLVED; never auto-close); SEC #2, #5, §ProofLock; AGENTS |
| FR-16 | Security | Backend | Admin routes 403 on missing/wrong/unset key with no default credential; citizen routes require the matching token and are rate-limited; protected records 403 on general memory/queue exposure; responses and traces never expose token hashes or private descriptions. | BRIEF (never bypass RBAC/policy authorization); SEC #7; API errors |
| FR-17 | Cross-cutting (M7/delivery) | Shared | `docs/integration/HANDOFF.md`, `API_CONTRACT_MATRIX.md`, `TEST_RESULTS.md` exist and record only executed evidence: working vs mock vs gap, exact commands and outcomes including failures, and remaining contract gaps. | BRIEF (docs); MATRIX; TR |
| FR-18 | Cross-cutting (M4/M7/M8) | Shared | Unimplemented routes/actions stay labelled as gaps and are never called as if live; no fabricated transcription, integration or success response; planned endpoints in `API` remain marked NOT IMPLEMENTED. | BRIEF (no invented integrations); AGENTS; API "Planned additions" |

---

## 5. Acceptance criteria

Environment for all commands (from `TR`):

```powershell
$env:PYTHONPATH = "backend"; $env:HF_HUB_OFFLINE = "1"
```

| Ref | Command |
|---|---|
| V1 | `python -m pytest backend/tests -q -rs` |
| V2 | `python scripts/sprint_acceptance.py` |
| V3 | `python test_integration.py` |
| V4 | `python test_m3.py` |
| V5 | `python test_m4_adapter.py` |
| V6 | `python test_m5_m6_m7.py` |
| V7 | `python test_m8_voice.py` |
| V8 | `python test_m2_cases.py` |
| V9 | `git diff --check` |

Optional voice leg: set `SPRINT_WAV` to a synthetic spoken WAV before V2.

### AC-A — Normal grievance
**Given** a synthetic routine complaint (water-supply leakage, C003, `broad_location=Hadgaon`) and a
caller-supplied `confirmation_event(confirmed=True, authenticated=True)`
**When** `run_graph` executes through the action node against the in-process backend
**Then** `resumed=true`; `route=eligible`; `human_review_required=false`; `action_result.real_call=true`
with `status=ASSIGNED` and matching persisted read-back; `auto_close_decision.allowed=false` at filing;
the 8-node audit and a sanitized export containing the created `grievance_id` (and no complaint text or
actor identity) are produced.

### AC-B — Sensitive grievance
**Given** a complaint meaning a live exposed wire near a school
**When** the graph runs with an authenticated confirmation event, both with E5 available and with E5 forced unavailable
**Then** `effective_category_id=C010`, `is_protected=true`, `human_review_required=true`, backend `status=HUMAN_REVIEW`
with filing success (filing is not blocked), `auto_close_decision.allowed=false`; the backend case has no work order;
`fixed=true` feedback returns `SENSITIVE_HUMAN_ONLY` and `auto_closed=false`.

### AC-C — Similar-case retrieval
**Given** the synthetic history corpus contains protected records and a query has known near-duplicates
**When** `search(query, k)` and `GET /api/officer/case-memory/{gid}` are exercised
**Then** rows expose only `historical_grievance_id`/`category_id`/`score`/`basis`; IDs are preserved verbatim;
protected records never appear; `mode` is `semantic` only with real embedding scores, else `lexical_fallback`,
and `is_semantic_rag` matches; the API label is `LEXICAL_BASELINE_NOT_VECTOR_RAG`; an empty query returns an
explicit status; protected case memory returns 403.

### AC-D — Agent action persistence
**Given** a confirmed routine case and its persisted work order
**When** an authorized adapter completes the order and a freshly constructed adapter re-reads the officer queue
after the first adapter is closed
**Then** completion is persisted (`COMPLETED`, visible to the fresh adapter); repeat completion is refused
(`ALREADY_COMPLETED`/409); a wrong or missing admin key is `DENIED`/403; a forced read-back failure reports
`READBACK_FAILED` with `success=false`.

### AC-E — Incident grouping
**Given** two or more related non-protected synthetic grievances
**When** M5 candidates are generated and an authorized officer persists a group adding both members, including a
repeated add and a no-key attempt
**Then** every candidate is `REVIEW_REQUIRED` with rationale/evidence and only source IDs; group creation without
a key is 403; the repeated member add is idempotent; `GET` returns both distinct
`grievance_id`s with member status/category unchanged; protected cases are absent from candidates; no member is
closed or merged.

### AC-F — SLA
**Given** a confirmed case whose category has `sla_days` in the Category Master
**When** confirm persists `due_at` and M6 assesses a simulated clock
**Then** `due_at − confirmed_at` equals `sla_days` (sub-second tolerance); OVERDUE and DUE_SOON cases are alerted
and far-future cases are not; `automatic_actions_taken=0`; protected alerts carry `HUMAN_REVIEW_ONLY_NO_AUTO_ACTION`;
the baseline is `model_trained=false`/`NOT_PREDICTIVE`.

### AC-G — Citizen dispute
**Given** a confirmed case
**When** the citizen submits `fixed=false`, a clearance is attempted with **no** open dispute, and an authorized
clearance is then applied to the open dispute
**Then** the dispute sets `REOPENED` with `auto_closed=false` and an audit `DISPUTE`; a `fixed=true` attempt before
clearance returns `OPEN_DISPUTE` with `auto_closed=false`; the no-dispute clearance is refused with a 4xx and
writes **no** `CLEAR_DISPUTE` or state change; the authorized clearance returns success and persists exactly one
`CLEAR_DISPUTE` event for that case; unauthenticated clearance is 403.
*(Repeat-clearance and missing-case response codes: see Q-2.)*

### AC-H — Voice honest fallback
**Given** no genuine speech fixture exists in the repo
**When** transcription receives a missing file, empty audio, or an unavailable ASR model
**Then** status is `ERROR`/`EMPTY_AUDIO`/`MODEL_UNAVAILABLE`, transcript is empty and `real_call=false` on failure,
`needs_review=true`, and `safe_dict()` omits the transcript; `to_intake_input(result, "   ")` raises `ValueError`,
while non-empty edited text yields `IntakeInput.raw_description` equal to the edit; no accuracy claim is made.

### AC-S1 — Protected case cannot auto-close
**Given** a Category Master row with `sensitive=true` or `identity_hiding=true`
**When** confirmation, `fixed=true` feedback, or agent `submit_feedback` is attempted
**Then** no flow reaches `CLOSED`; the rule is `SENSITIVE_HUMAN_ONLY` or `IDENTITY_PROTECTED_HUMAN` with
`human_review=true`; sensitive confirmation creates no work order; no path auto-rejects.

### AC-S2 — Confirmation required
**Given** a newly created server draft
**When** no confirmation (or an invalid/unauthenticated one) is presented, or a graph run is invoked without an
authenticated event
**Then** the case stays `DRAFT` with no `department_id`, `due_at` or work order; the graph does not reach `action`;
the rejection is recorded as `NO_AUTHENTICATED_CONFIRMATION`; missing token is 422, invalid token 403, and the
second confirm is 409.

### AC-S3 — Disputed case cannot close
**Given** a confirmed case with an unresolved dispute
**When** `fixed=true` is submitted through citizen feedback or the agent path
**Then** `auto_closed=false` with rule `OPEN_DISPUTE` and status is not `CLOSED`.

### AC-S4 — Admin authorization fails closed
**Given** `NIVARAN_DEMO_ADMIN_KEY` is unset, empty, or mismatched
**When** any officer or agent route is called
**Then** 403 with no state change and **no default credential accepted**; a citizen token does not authorize officer
routes; protected case memory returns 403.

### AC-S5 — PII not in traces or responses
**Given** payloads produced by a graph run, trace export, tracking read and officer queue
**When** they are inspected
**Then** the trace/export contains no complaint text, citizen token, token hash, actor identity, nested object, or
value longer than 80 chars, with `sanitized=true` and `contains_pii=false`; tracking omits `token_sha256` and
`description_private`; protected queue descriptions render as `[PROTECTED]`.

### AC-O1 — Correlation IDs in observability
**Given** a graph run with a backend action
**When** the trust trail is exported
**Then** the payload has `trace_id` (32 hex) and `thread_id`; every event has `trace_id`, monotonic `seq`, `ts`,
`node`, `action`; `NIVARAN_TRACE_DIR/<trace_id>.json` exists and `trace_saved=true`; a failed export yields
`trace_saved=false` with no success claim.

### AC-O2 — Structured audit, no chain-of-thought
**Given** persisted audit events and trace events from a confirmed case
**When** an officer reads `/api/officer/audit` or a reviewer inspects a trace
**Then** audit rows expose actor/action/created_at/rule_code/redacted reason; trace events contain only allowlisted
structured keys; no prompt, chain-of-thought, or free-text model-reasoning field exists; policy outcomes use stable
codes (`SENSITIVE_HUMAN_ONLY`, `OPEN_DISPUTE`, `PROOFLOCK_PASSED`, …).

### AC-O3 — Correlation across the AI→backend boundary
**Given** one graph run that dispatches to the backend
**When** `final_state.correlation_key`, the action audit event, the sanitized trace, and the persisted grievance are compared
**Then** the same `corr:` label appears in the action event and trace, and the trace's `grievance_id` equals the
persisted case; the documentation states the label is **not** backend idempotency and that a second run can create
a second grievance.

### AC-D1 — Integration documentation
**Given** the integration branch
**When** the handoff is reviewed
**Then** `docs/integration/HANDOFF.md` exists and covers working vs mock vs gap, exact commands and results, known
failures, and contract gaps; `API_CONTRACT_MATRIX.md` lists every registered route with caller/auth and evidence
(or "route exists, no runtime evidence"); `TEST_RESULTS.md` records exact commands and observed outcomes on the
integration branch, including failures, and claims no unexecuted pass.

### AC-D2 — Git safety
**Given** the integration worktree
**When** the sprint is closed
**Then** the branch is `integration/ai-backend-final`; `git status --porcelain` shows only intended doc/test changes;
`git log --oneline origin/develop..HEAD` contains the integration commits and no sprint commit was merged into
`develop`/`main`; teammate heads recorded in `HANDOFF` are unchanged by this work; `git reflog` shows no
force-push/reset of teammate branches; `git diff --check` exits 0.

---

## 6. Traceability

Status is a **static** assessment from the cited docs/code at the time of writing, not a fresh run. Only §5
commands produce authoritative results.

| AC | FRs | Command(s) | Test evidence | Status |
|---|---|---|---|---|
| AC-A | FR-2,4,6,15 | V3, V4, V2 | `test_integration.py` Scenario A; `test_m3.py` Flow A; probe lines 13–21 | PASS (implementer-reported 31/31, 43/43) |
| AC-B | FR-3,4,15 | V3, V4, V1, V8 | `test_integration.py` Scenario B; `test_m3.py` Flow B + "Finding 2"; `test_api.py::test_sensitive_case_never_creates_autoclose_path`; `test_policy.py::test_every_sensitive_category_never_auto_closes`; `test_m2_cases.py` | PASS |
| AC-C | FR-1 | V1, V2 | `test_retrieval.py::test_protected_records_excluded_from_general_corpus`, `::test_grievance_ids_preserved_verbatim`, `::test_empty_query_returns_explicit_status`, `::test_model_unavailable_is_labelled_lexical_fallback`, `::test_fallback_never_returns_protected_records`, `::test_semantic_ranking_returns_ranked_source_ids`; `test_security.py::test_case_memory_blocks_protected_case` | PASS; V2 prints mode/scores only (no assert) |
| AC-D | FR-6 | V5, V2, V1 | `test_m4_adapter.py`; probe "Independent adapter reopened…"; `test_m3.py` "Finding 3"; `test_security.py::test_officer_work_complete_missing_key_403`, `::test_officer_work_complete_wrong_key_403` | PASS (25/25) |
| AC-E | FR-8,9 | V3, V2, V1, V6 | `test_integration.py` Scenario C group checks; probe incident block (403 → 201 → idempotent membership); `test_m5_m6_m7.py` M5; `test_security.py::test_list_incident_members_admin_with_group`, `::test_protected_case_not_in_incident_candidates` | PASS |
| AC-F | FR-10,11 | V2, V6, V3 | probe SLA assert (`due − confirmed == sla_days`); `test_m5_m6_m7.py` M6; `test_integration.py` Scenario C | PASS |
| AC-G | FR-7,15 | V1, V2 | `test_api.py::test_citizen_dispute_reopens_not_auto_closes`; `test_security.py::test_dispute_blocks_closure_until_resolved`; `test_database_reliability.py::test_confirm_then_feedback_workflow_atomic`; **REQUIRED:** assert `clear_dispute` 4xx/success in V2 or a new backend test | **FAIL** — clearance 500 (`6 values for 7 columns`, `TR`) |
| AC-H | FR-14 | V7, V2 (`SPRINT_WAV`) | `test_m8_voice.py` (missing/empty/model-unavailable, `safe_dict`, `to_intake_input`) | PASS (14/14; accuracy UNVERIFIED) |
| AC-S1 | FR-3,15 | V1, V4 | `test_policy.py::test_every_sensitive_category_never_auto_closes`, `::test_identity_protected_requires_restricted_handling`; `test_api.py::test_sensitive_case_never_creates_autoclose_path`; `test_m3.py` Flow B | PASS |
| AC-S2 | FR-4,5 | V1, V4 | `test_api.py::test_routine_requires_officer_completion_plus_citizen_confirmation`; `test_security.py::test_confirm_missing_token_422`, `::test_confirm_invalid_token_403`, `::test_confirm_twice_rejected`; `test_m3.py` Finding 1 + unauthenticated edge + Flow C | PASS |
| AC-S3 | FR-15 | V1 | `test_security.py::test_dispute_blocks_closure_until_resolved`; `test_api.py::test_citizen_dispute_reopens_not_auto_closes`; `test_policy.py::test_prooflock_blocks_premature_closure` | PASS |
| AC-S4 | FR-16,7 | V1 | `test_security.py` admin suites; **REQUIRED:** `test_agent_run_rejects_when_admin_key_unset` (does not exist) | **FAIL** — `/api/agent/run` accepts literal default `test-key-not-for-production` when env unset (`main.py:344–348`) |
| AC-S5 | FR-12,13,16 | V6, V3, V1 | `test_m5_m6_m7.py` M7; `test_integration.py` Scenario A trace; `test_security.py::test_sensitive_case_private_description_not_leaked_in_tracking`, `::test_queue_masks_protected_case_description`; `test_retrieval.py::test_redact_masks_phone_and_email` | PASS |
| AC-O1 | FR-12,13 | V3, V6 | `test_integration.py` Scenario A (trace file + grievance link); `test_m5_m6_m7.py` export; `HANDOFF` `trace_saved=false` note | PASS |
| AC-O2 | FR-13 | V1, V4, V6 | `test_security.py::test_tracking_audit_reasons_are_redacted`; `test_m3.py` Flow A node set; `test_m5_m6_m7.py` `verify_sanitized` | PASS via allowlist; explicit no-CoT assertion REQUIRED |
| AC-O3 | FR-13 | V3, V2 | `test_integration.py` Scenario A; probe repeat-confirm 409; `HANDOFF` idempotency note | PARTIAL — label present in code/trace; equality assertion REQUIRED |
| AC-D1 | FR-17 | file checks | `Test-Path docs/integration/HANDOFF.md`; review of matrix + results | PASS — `HANDOFF.md` created 2026-12-02 with current state, commands, blockers and next actions |
| AC-D2 | FR-17 | V9 + `git rev-parse --abbrev-ref HEAD`; `git status --porcelain`; `git log --oneline origin/develop..HEAD`; `git reflog`; `git ls-remote --heads origin` | Worktree HEAD confirmed as `integration/ai-backend-final` | PARTIAL — no command output recorded |

**AC count: 18** (A–H = 8; S1–S5 = 5; O1–O3 = 3; D1–D2 = 2).

---

## 7. Assumptions (labelled)

- **AS-1** Module IDs M1–M8 follow `AIH` §1, not an external standard.
- **AS-2** "Independent of the frontend" means in-process FastAPI `TestClient` plus standalone Python suites;
  no browser is required to accept A–H.
- **AS-3** The backend is authoritative for policy, tokens and state; AI output is advisory only (`SEC`, `AGENTS`).
- **AS-4** All fixtures are synthetic Nanded data; no paid API, network ASR, or external notification is required
  (`HF_HUB_OFFLINE=1` is acceptable, and semantic mode may degrade to labelled `lexical_fallback` — acceptance must
  not require `mode=semantic`).
- **AS-5** AC-C is M1 similar-case retrieval; grouping is AC-E. They are different evidence paths (`MATRIX` notes the
  backend serves lexical results while the graph uses `app.retrieval.query.search`).
- **AS-6** Pass counts in `HANDOFF`/`AIH` are implementer-reported, not independently re-executed for this FRS.
- **AS-7** `docs/integration/HANDOFF.md` is a new sprint-facing artifact; root `docs/HANDOFF.md` remains the
  historical M2/M3 record and is not replaced.

## 8. Open questions (only where the brief is genuinely ambiguous)

- **Q-1 — Human-review transition scope.** `HANDOFF` asks for "an authorized human-review transition", but no route
  exists and the brief only forbids *bypassing* human review. Is implementing it in this sprint, or documenting the
  gap? If in scope, FR-7 gains a sub-requirement and AC-B needs a follow-on case.
- **Q-2 — Dispute-clearance edge codes.** `HANDOFF` says to "specify repeated clearance and missing-case responses".
  Required: one deterministic contract (e.g. 409 repeat, 404 missing) or an explicit idempotent 200. Until decided,
  AC-G asserts only "deterministic 4xx + no state change" for the no-dispute case.
- **Q-3 — Authoritative interpreter.** `TR` records system Python 3.11 for AI suites but the project venv for
  `pytest backend/tests`, and says the venv could not import LangGraph. Which interpreter produces the sprint's
  official acceptance record? This affects whether V1 and V3–V7 form one reproducible run.

### Resolutions (integration lead, 2026-12-02)

- **Q-1:** the missing `HUMAN_REVIEW -> ASSIGNED` approval/assignment transition is backend-owned. Do not invent it
  in the integration branch; it is documented as blocker **B5** in `BACKEND_ISSUES_FOR_SAMRUDDHI.md`. AC-B remains
  "no bypass / no unauthorized mutation", and the approval flow is reported **Blocked (backend owner)**.
- **Q-2:** use deterministic 4xx with no state change — **404** missing grievance, **409** repeated clearance or no
  open dispute. This belongs to backend issues **B1/B9**; the integration probe records the observed 500 and checks
  that the feedback note/state is unchanged before and after.
- **Q-3:** authoritative interpreter is
  `C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe` (has `langgraph`,
  `sentence-transformers`, `faster-whisper`; the project `.venv` lacks `langgraph` and `faster-whisper`).
  Baseline 2026-12-02: `python -m pytest backend/tests -q` -> **158 passed in 460.89s**.
- **Voice evidence:** synthetic English SAPI WAV transcribed locally with `faster-whisper:small`
  (`real_call=True`, `status=OK`, `detected_language=en`, `avg_logprob=-0.3598`); it misheard "Bhokar" as
  "Bukkar", confirming citizen review/edit is mandatory. Hindi/Marathi recognition remains unverified (no genuine
  hi/mr fixture or installed hi/mr voice).

---

## 9. Approval

Implementation of FAIL/MISSING items must not start until this FRS is approved. Reply with:
**approve as-is**, **approve with changes** (list), or **reject** (reason).
