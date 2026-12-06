# FRONTEND_INTEGRATION_HANDOFF

**Backend owner:** Nidhi (backend, AI/LLM, RAG, voice, DB, auth, APIs, integration)
**Frontend owners:** Arati, Sai, Shreya (UI/UX, frontend engineering, frontend API integration, frontend testing)

Branch: `integration/ai-backend-final`
Baseline commit at time of writing: `3ad24eb8fa29751e8c8e0a975635a591df9285ba`
Document verified against source on 2026-12-04. Every endpoint below was extracted from `backend/app/main.py` by AST, not from memory or planning documents.

> Rule: this file describes **implemented** behaviour only. Anything not implemented is listed in §9 as pending. Do not build against a pending contract without confirming it here first.

---

## 1. Which URL am I looking at?

There are two frontends running from the **same commit** on this laptop. They are not different frontends.

| URL | Source | Mode | Backend |
|---|---|---|---|
| `http://localhost:3000` | `nivaran-ai-integration/frontend` | `next dev` (hot reload) | `http://127.0.0.1:8000` |
| `http://127.0.0.1:3100` | `nivaran-ai-integration/frontend` | `next start` (production build) | `http://127.0.0.1:8000` |
| `http://127.0.0.1:3001` | **nothing is listening** | — | — |

Consequences of this setup:

- Visual/behavioural differences between :3000 and :3100 are **build-mode differences**, not different codebases.
- `frontend/.next` is shared by the running dev server and any `next build`. Running a production build while the dev server is up clobbers its artifacts and can cause transient `500` responses on :3000 until the dev server recompiles. If :3000 breaks after a build, reload once; do not change code to "fix" it.
- Do not report a bug seen on one port without checking the other, and state which port and mode you used.

Because both ports point at the same API base, differences in data are not explained by the port. Data differences come from the backend database — see §2.

---

## 2. Local startup

### Backend

```powershell
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration"
$env:PYTHONPATH="backend"
$env:NIVARAN_DB_PATH="nivarandemo.sqlite3"          # isolated temp DB for QA runs
$env:NIVARAN_DEMO_ADMIN_KEY="dev-admin-key-local"    # local demo gate for officer/admin routes
$env:NIVARAN_LLM_PROVIDER="none"                     # or local/openai_compatible
$env:HF_HUB_OFFLINE="1"                              # when using cached local models
$env:NIVARAN_SLA_AUTO_SCAN_INTERVAL="0"              # <=0 disables the background SLA scan
$env:NIVARAN_CORS_ORIGINS="http://localhost:3000,http://127.0.0.1:3000,http://localhost:3100,http://127.0.0.1:3100"
.\.venv-gpu\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health check: `GET http://127.0.0.1:8000/health`

### Frontend

```powershell
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration\frontend"
$env:NEXT_PUBLIC_NIVARAN_API_BASE="http://127.0.0.1:8000"
npm install
npm run dev -- -p 3000
```

**Correct environment variable name: `NEXT_PUBLIC_NIVARAN_API_BASE`.**
It is read once, in `frontend/lib/api.ts:1`, with a fallback of `http://127.0.0.1:8000`. Any other name (including the previously documented `NEXT_PUBLIC_API_BASE_URL`) has **no effect**. Because Next.js inlines `NEXT_PUBLIC_*` at build time, a production build must be rebuilt after changing it.

Production build: `npm run build`, then `npm run start -- -p 3100`.

### Required backend environment for officer/admin UI

Every officer/admin endpoint requires the header `X-Demo-Admin-Key` matching `NIVARAN_DEMO_ADMIN_KEY`. Without the backend variable set, the gate cannot pass. This is a **local demo gate, not authentication** — see §3.

---

## 3. Authentication and authorization (as implemented)

| Client | Mechanism | Header/field |
|---|---|---|
| Citizen tracking and lifecycle | one-time `citizen_token` returned on draft creation; server stores only its SHA-256 | `X-Citizen-Token` header for `GET`, `citizen_token` body field for `POST` |
| Officer / admin | shared demo key | `X-Demo-Admin-Key` header |
| Public intake | none | — |

Facts the frontend must respect:

- `POST /api/grievances` returns the raw `citizen_token` **once**. The backend cannot re-issue it. If the UI loses it, the citizen loses access to that grievance. Persist it only where the existing UI already does, and never in logs, analytics, or error reports.
- CORS allows the `X-Citizen-Token` and `X-Demo-Admin-Key` headers (see `main.py` CORS middleware). A new header needs a CORS change; a new origin needs `NIVARAN_CORS_ORIGINS`.
- Token verification is rate-limited against brute force (`_is_token_rate_limited` / `_record_token_failure`).
- The demo admin key is **not** acceptable as production authentication. Session/login/token auth, roles, jurisdiction and per-case ownership are pending backend work (§9). Do not build UI that assumes those exist, and do not invent a login contract.

---

## 4. Grievance states (the only six that exist)

`DRAFT` → `HUMAN_REVIEW` **or** `ASSIGNED` → `AWAITING_CITIZEN` → `CLOSED`

plus `REOPENED`, reachable from citizen dispute and returning to `ASSIGNED`.

- `DRAFT` — created by `POST /api/grievances`, **not submitted**. Nothing is routed yet.
- `HUMAN_REVIEW` — policy gate chose human review instead of auto-assignment (sensitive/identity-hiding/low-confidence cases).
- `ASSIGNED` — routed to a department with a work order and an SLA due date.
- `AWAITING_CITIZEN` — work order completed; the citizen must confirm or dispute.
- `REOPENED` — citizen said "not fixed". Same grievance ID; a dispute record is written; a corrective work order is expected.
- `CLOSED` — citizen confirmed fixed (`fixed=true`) with no open dispute.

There is **no `RESOLVED` state**. "Resolved" is a policy outcome, not a status value. Never render `CLOSED` as "resolved and verified" before the citizen confirmation path has run.

Hard rules the backend enforces, which the UI must not promise otherwise:

- A draft is not a submission until `/confirm`.
- Sensitive or identity-hidden cases are never auto-closed and never silently merged.
- A citizen dispute never creates a second grievance; it reopens the same one.
- `POST /feedback` returns `409` for `DRAFT` (confirm first) and for `CLOSED` (a separate appeal workflow does not exist yet).

---

## 5. API inventory — implemented today

29 unique method+path pairs. All paths are relative to `API` in `frontend/lib/api.ts`.

### 5.1 Public / system

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/` | none | service root |
| GET | `/health` | none | health + capability flags |
| GET | `/api/categories` | none | active categories (Category Master) |
| GET | `/api/departments` | none | departments |

`GET /api/categories` item: `{category_id, category, subcategory, sensitive, identity_hiding}`.

### 5.2 Citizen intake, AI and voice (unauthenticated)

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/intake/draft` | `{description, category_id?, broad_location?, language?, request_id?, request_secret?}` | structured draft, see §6 |
| POST | `/api/intake/clarify` | same + `clarification_response` (required) | same shape + `clarification_applied: true` |
| POST | `/api/voice/transcribe` | multipart: `audio` (file), `consent` (bool, must be true), `language` (`en\|hi\|mr\|auto`) | transcript, see §7 |

The intake request field is **`category_id`**, not `category_hint`. The backend maps it internally to a category hint: `_intake_response(..., category_hint=body.category_id, ...)`. Sending `category_hint` from the client is silently ignored.

Limits: audio ≤ 10 MB, ≤ 120 s, one of `.wav .mp3 .m4a .webm .ogg .flac`. Missing or false `consent` → `422`.

### 5.3 Grievance lifecycle (citizen-token protected)

| Method | Path | Auth | Request | Response |
|---|---|---|---|---|
| POST | `/api/grievances` | none | `{description, category_id, broad_location?, request_id?, ...}` | `201` with `{grievance_id, citizen_token, status:"DRAFT", next_step}` |
| POST | `/api/grievances/{gid}/confirm` | body `citizen_token` | `{citizen_token}` | `{grievance_id, status, policy_rule, due_at, department_id}`; `409` if already confirmed |
| GET | `/api/grievances/{gid}` | `X-Citizen-Token` header | — | grievance row without `token_sha256`/`description_private`, plus `audit: [{action, rule_code, reason, created_at}]` |
| POST | `/api/grievances/{gid}/feedback` | body `citizen_token` | `{citizen_token, fixed: bool, note?}` | `fixed=false` → `{status:"REOPENED", auto_closed:false, reason, dispute_id}`; `fixed=true` → closure path; `409` on `DRAFT`/`CLOSED` |

The tracking token goes in a **header** for `GET` and in the **body** for `POST`. Do not send it in the query string.

### 5.4 Officer / admin (`X-Demo-Admin-Key`)

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/officer/queue` | `{cases: OfficerCase[], work_orders: WorkOrder[]}` |
| POST | `/api/officer/work-orders/{order_id}/complete` | complete a work order; `completion_note` ≥ 15 chars; sets `AWAITING_CITIZEN` where applicable |
| POST | `/api/officer/grievances/{gid}/review` | `{decision: "approve"\|"reject"\|"escalate", reviewer, reason}`; approve may create a corrective work order for a reopened case |
| GET | `/api/officer/audit` | audit events, PII-redacted |
| GET | `/api/officer/insights?simulate_days_ahead=N` | incident candidates + SLA alerts; triggers an idempotent SLA scan |
| POST | `/api/officer/sla/scan?simulate_days_ahead=N` | manual SLA scan, deduplicated |
| GET | `/api/officer/case-memory/{gid}` | similar-case retrieval; blocked for protected cases; no raw complaint text |

### 5.5 Agent / orchestration / incidents / notifications (`X-Demo-Admin-Key`)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/agent/run` | `{action, payload?, citizen_token?}`; authorized deterministic actions incl. `clear_dispute` |
| POST | `/api/agent/graph/run` | LangGraph execution; **admin only**, not for citizen UI |
| POST | `/api/agent/converse` | `{description, language?, broad_location?}`; LLM advisory only, never a decision |
| POST | `/api/incident-groups` | `{incident_id, rationale}` |
| GET | `/api/incident-groups/{incident_id}` | group + members |
| POST | `/api/incident-groups/approve` | `{category_id, broad_location, grievance_ids, rationale, incident_id?}` → `{..., merged, individual_identities_preserved}` |
| POST | `/api/incident-members` | `{incident_id, grievance_id}` |
| GET | `/api/incident-members/{incident_id}` | list members |
| DELETE | `/api/incident-members/{incident_id}/{grievance_id}` | split a member out; the grievance itself is preserved |
| GET | `/api/notifications` | `?channel=&state=`; deduplicated by event key |
| POST | `/api/notifications` | `{grievance_id, channel, state, event_key?}` |

### 5.6 `POST /api/agent/graph/run` — resolved duplicate registration

This path was previously registered **four times** in `main.py`. Because Starlette matches the first registered route, only the first definition was ever reachable and the other three were dead code. The duplicates have been removed; exactly one registration remains. The live contract is:

Request: `{description (required, 1–4000), language ("en" default), broad_location ("Nanded" default, ≤120), clarification_response (default ""), confirmation_event (object|null), thread_id (string|null)}`

Response: `{status:"OK", real_call, thread_id, trace_id, trace_saved, resumed, awaiting_confirmation, needs_clarification, confirmation_rejected, confirmation_reason, final_state, audit_trace}`

This endpoint is not called by the frontend. Treat it as an internal/admin integration surface.

---

## 6. Intake / AI advisory contract

`/api/intake/draft` and `/api/intake/clarify` return:

```jsonc
{
  "status": "...",
  "submitted": false,                 // always false — intake never submits
  "request_id": "...|null",
  "source_mode": "...",
  "structured_extraction": { "normalized_description", "extracted_facts", "urgency", "severity", "affected_population", "advisory_sentiment", "is_protected" },
  "category_suggestion": { "category_id", "confidence", "abstention_reason", "category_hint_received", "category_hint_applied" },
  "missing_fields": ["..."],
  "open_questions": ["..."],
  "editable_draft": { "description", "category_id", "broad_location", "language" },
  "retrieval_evidence": { ... },
  "llm_advisory": { "mode", "real_call", "provider", "model_id", "latency_ms", "structured", "error", "advisory_only": true }
}
```

Rules:

- **`advisory_only` is always `true`.** No LLM output may create, submit, close, merge or reclassify a grievance. Those are deterministic policy decisions.
- `llm_advisory.mode` is one of `llm_inference`, `deterministic_fallback`, `error_fallback`, `disabled`. Render the fallback honestly; never present a fallback as a successful model call.
- If the graph path fails, the endpoint still returns a usable draft with `graph_execution.engine: "direct_intake_fallback"` and `real_execution: false`. The UI must remain fully usable with the LLM disabled — manual entry always works.
- Intake can be slow with a local model. `request()` applies a 15 s `AbortSignal.timeout`. On timeout or abort, preserve everything the citizen typed; never discard and never auto-submit.
- Do not render raw JSON or raw prompt output to citizens.

---

## 7. Voice contract

`POST /api/voice/transcribe` returns `{status, real_call, transcript, editable_transcript, detected_language, language_hint, needs_review, error, source, duration_seconds, submitted, message}`.

- The transcript is **editable text**, never an auto-submitted complaint. `submitted` is always false.
- `needs_review: true` means the model was unsure — surface that.
- When voice is unavailable, return an honest unavailable state and let the citizen type. Never fabricate a transcript.

---

## 8. Geographic API — not implemented

**There are no geographic endpoints in the backend.** No router, no module, no route prefix. Anything that looks like PIN-code lookup, district/ward search, reverse geocoding, or jurisdiction resolution is **pending**, not shipped.

What exists today:

- `broad_location` — a free-text string on intake and on the grievance record. It is stored and displayed; it does not select a jurisdiction or a department.
- Department routing uses the Category Master's `responsible_department_id`, not geography.

A verified geographic V2 snapshot exists outside this repository (Session 2 artifacts) and has **not** been integrated. Do not build a location picker that implies autocomplete, validation, or jurisdiction lookup until the endpoints are recorded here.

---

## 9. Error handling contract

`frontend/lib/api.ts` throws `ApiError(message, status)`; it surfaces `detail` when the backend sends a string, otherwise a generic message.

| Status | Meaning in this backend | UI requirement |
|---|---|---|
| `401` / `403` | token or demo-key rejection | access-denied state; never leak whether the grievance ID exists |
| `404` | grievance/order/incident not found | not-found state; keep the entered ID visible for correction |
| `409` | state conflict (already confirmed, already closed, wrong state) | show the current state and the legal next action |
| `413` | audio > 10 MB | ask for a shorter recording |
| `422` | validation failure (`detail` string) | show the message inline on the offending field |
| `429` | token rate limit | back off; do not retry in a loop |
| `500` / `502` | server or unreadable response | retry/fallback, preserve input |
| network/timeout | `AbortSignal.timeout(15000)`, offline | fall back to the existing offline queue; never claim submission |

Never display stack traces, raw exception text, or internal IDs the citizen did not provide.

---

## 10. Frontend routes and journeys (current)

Implemented pages: `/`, `/citizen`, `/track`, `/officer`, `/setu`, `/about`, `/how-it-works`, `/help`.

**Citizen journey:** draft → explicit review → confirm → receipt with grievance ID + one-time token → track → confirm fixed or dispute. AI and voice are optional assists; manual entry must always complete the journey.

**Officer journey:** demo key → queue → case detail → work-order completion or review decision → case memory → SLA/insights → incident grouping → audit trail.

**Pending:** citizen accounts and login, officer login, admin console, jurisdiction-scoped views, evidence upload, account-scoped offline sync, notification delivery to real channels, geographic search.

---

## 11. Ownership boundaries

- **Backend / API / DB / AI / security:** Nidhi. Endpoint paths, request/response shapes, statuses, policy and auth rules change only here, in this document, and with the frontend owner notified.
- **Frontend / UI-UX / component behaviour / frontend tests:** Arati, Sai, Shreya. Do not restructure their pages, copy, or design system to suit backend convenience.
- Backend changes must stay backward compatible where practical, or land with this document updated in the same change.
- If a contract change is unavoidable, write it here first, state which frontend code breaks, and coordinate before merging.

---

## 12. Verification baseline (last recorded run)

| Check | Command | Result |
|---|---|---|
| Browser E2E | `npx playwright test` (`frontend/e2e/lifecycle.spec.ts`) | 3/3 pass on an isolated DB (2026-12-04) |
| LLM adapter | `pytest backend/tests/test_llm_adapter.py -q` | 13 pass |
| Dispute/SLA | `pytest backend/tests/test_dispute_recovery_and_sla.py -q` | 8 pass |
| Frontend build | `npm run build` | passes |

Re-run these after any contract change. A green build alone is not evidence that a journey works.
