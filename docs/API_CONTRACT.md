# Canonical API contract — `/api`, NOT `/api/v1`

**Read actual code in `backend/app/main.py` before editing.** This contract documents the local starter, not the eventual nationwide production APIs.

Backend base: `http://127.0.0.1:8000`; Next.js browser clients use `NEXT_PUBLIC_NIVARAN_API_BASE`. Default CORS allows local origins on ports `3000`, `5174`, and `5175`.

| Method | Endpoint | Who | Behavior |
|---|---|---|---|
| GET | `/` | Public local | Legacy static fallback page; not an API workflow |
| GET | `/health` | Public local | Reports configured/importable integration capabilities and geography mode/scope/connection status; it exposes no filesystem paths or credentials and does not claim model weights are loaded or external services are connected |
| GET | `/api/categories` | Public local | 30 policy categories, nonprivate fields |
| GET | `/api/departments` | Public local | 20 **synthetic** department records + source metadata |
| GET | `/api/citizen/dashboard` | Authenticated citizen | Account-scoped counts, recent grievances, and local notification count; no-store |
| GET | `/api/citizen/grievances` | Authenticated citizen | Account-scoped grievance history, including multiple drafts; supports `status`, `page`, and `limit` |
| POST | `/api/intake/draft` | Public | Returns an editable recommendation and a durable LangGraph checkpoint paused before confirmation; does not create a grievance |
| POST | `/api/intake/clarify` | Public | Re-runs the advisory draft with citizen-provided clarification; does not create a grievance |
| POST | `/api/grievances` | Citizen, optionally with own account session | Creates a persisted SERVER DRAFT only; returns `grievance_id` and private `citizen_token`; protected-category conflicts and unresolved geography are retained for review, not silently routed |
| PATCH | `/api/grievances/{gid}` | Owning citizen session or legacy tracking token | Edits an owned draft; safety and geography checks run again; a confirmed unresolved case may update incident location only and remains in human review |
| POST | `/api/grievances/{gid}/confirm` | Owning citizen session or legacy tracking token | Explicitly confirms a draft; captures the current jurisdiction-scoped policy version and SLA snapshot; protected conflicts, quarantined geography, or unresolved jurisdiction create no routine work order or staff assignment |
| GET | `/api/grievances/{gid}` | Owning citizen session or legacy tracking token | Returns the caller's case status, persisted safe `review_reason` when held for human review, safe audit, work-order state, and ProofLock-oriented resolution status |
| POST | `/api/grievances/{gid}/evidence` | Owning citizen session or legacy tracking token | Adds idempotent text metadata about citizen evidence; binary uploads and external URLs are not accepted |
| GET | `/api/grievances/{gid}/evidence` | Owning citizen session or legacy tracking token | Reads evidence metadata for that case only |
| POST | `/api/grievances/{gid}/feedback` | Owning citizen session or legacy tracking token | Backward-compatible `fixed` feedback plus `resolution=partial`; partial or disputed outcomes cannot close the case |
| GET | `/api/officer/queue` | Authenticated officer, regional admin, or auditor | Only in-scope cases; supports `search`, `status`, `category_id`, `department_id`, `overdue`, `page`, and `limit`; the category filter uses effective policy category, while responses include selected and effective IDs separately; protected cases remain sanitized |
| GET | `/api/officer/dashboard` | Authenticated officer or regional admin | Scoped status, SLA, notification, and personal workload counts |
| GET | `/api/officer/grievances/{gid}/workbench` | Authorized officer, regional admin, or delegated protected reviewer | Policy reasons, retrieval-based AI advisory, hybrid Case Memory (BM25-only fallback when E5 is unavailable), review status, work orders, and sanitized Trust Trail |
| POST | `/api/officer/work-orders/{order_id}/claim` | Authorized officer | Atomically claims an unassigned in-scope work order; completion is restricted to its assignee when claimed |
| POST | `/api/admin/grievances/{gid}/assignment` | In-scope regional administrator | Assigns/reassigns an active officer or transfers department only when the receiving officer is authorized for the same case jurisdiction |
| POST | `/api/officer/work-orders/{order_id}/complete` | Authorized officer or regional admin session | Saves a completion **assertion**, not resolution; protected cases require active review delegation |
| POST | `/api/officer/work-orders/{order_id}/evidence` | Authorized officer or regional admin session | Stores idempotent, redacted evidence metadata only; no binary upload or external URL |
| POST | `/api/officer/grievances/{gid}/corrective-actions` | Authorized officer or regional admin session | Opens a human-authorized corrective action for a reopened or partially resolved case |
| POST | `/api/officer/notifications/{notification_id}/acknowledge` | Authorized officer or regional admin session | Acknowledges an in-scope operational notification and records the outcome |
| GET | `/api/officer/audit` | Authenticated officer, regional admin, or auditor | Audit events are filtered to cases the caller may read |
| GET | `/api/officer/insights` | Authenticated officer, regional admin, or auditor | Read-only in-scope SLA risk summaries and review-only incident candidates; candidates require semantic, temporal, category, and validated-geography evidence; optional `simulate_days_ahead` is explicitly labeled |
| POST | `/api/officer/sla/scan` | Regional administrator session | Persists idempotent deterministic alerts only for cases in the administrator's authorized scope |
| POST | `/api/incident-groups/{incident_id}/status` | Authorized officer or regional administrator | Updates incident coordination status; resolving a group requires every member grievance to already be closed and never closes individual grievances |
| GET | `/api/officer/grievances/{gid}/review` | Explicitly delegated officer or regional administrator | Returns a sanitized protected-case review context; identity-hidden descriptions remain withheld |
| POST | `/api/officer/grievances/{gid}/review` | Authorized officer or regional administrator session | Applies a human review decision; protected cases require explicit jurisdiction-scoped delegation |
| GET | `/api/officer/case-memory/{gid}` | Authorized officer or regional admin session | Supporting hybrid retrieval for an in-scope non-protected case; BM25-only fallback is explicitly labeled; auditors and protected cases are denied |
| POST | `/api/agent/run` | Citizen session/tracking token or authenticated staff session, per action | Citizen actions retain owner/tracking checks; staff actions enforce role, geography, department, and workflow policy |
| POST | `/api/agent/converse` | Authenticated account session | Advisory-only analysis. LLM inference is disabled by default; explicit local opt-in uses cached files only. External inference is blocked for grievance data. Any suggested category policy metadata is read from the Category Master. |
| POST | `/api/agent/graph/run` | Officer or regional administrator session | Runs an advisory workflow; caller confirmation cannot replace the citizen confirm endpoint |
| POST | `/api/incident-groups/approve` | Authorized officer or regional administrator session | Groups only in-scope, non-protected cases with the same validated incident location; individual tickets remain separate |
| GET | `/api/incident-groups/{incident_id}` | Authorized officer, regional administrator, or auditor session | Returns only groups whose members are within the caller's read scope; cross-scope lookups are hidden; protected complaint descriptions and broad locality are redacted unless review access is authorized |
| POST | `/api/incident-groups` | Authenticated officer or regional administrator | Creates an empty `OPEN` coordination group associated with its creator; duplicate IDs return `409` |
| POST | `/api/incident-members` | Authenticated officer or regional administrator | Adds a non-draft, in-scope grievance to an accessible group; requires `incident_id` and `grievance_id`; the grievance itself is not merged |
| GET | `/api/incident-members/{incident_id}` | Authenticated officer, regional administrator, or auditor | Lists accessible group members with protected descriptions and broad locality redacted unless review access is authorized; empty/missing groups return `404` |
| DELETE | `/api/incident-members/{incident_id}/{grievance_id}` | Authenticated officer or regional administrator | Removes only the membership relation after group scope checks; preserves the grievance record and its audit |
| GET/POST | `/api/notifications` | Read: owning citizen or in-scope staff; create: regional administrator | Citizen notifications are filtered to owned cases; all notifications remain local and no external sends are triggered |
| POST | `/api/auth/staff/{target_user_id}/review-delegations` | Regional administrator | Grants an eligible officer or regional administrator protected-review authority within both parties' validated jurisdictions |
| DELETE | `/api/auth/staff/{target_user_id}/review-delegations/{delegation_id}` | Granting regional administrator | Revokes that explicit review delegation; access stops on the next request |
| GET | `/api/admin/dashboard` | Regional administrator | Jurisdiction-scoped case, quality, staff and incident metrics |
| GET | `/api/admin/grievances` | Regional administrator | Filtered and paginated jurisdiction oversight; protected descriptions are withheld |
| GET | `/api/admin/staff` | Regional administrator | Lists only directly managed staff within the administrator's jurisdiction |
| PATCH | `/api/admin/staff/{target_user_id}` | Regional administrator | Manages direct staff activation/delegation limits; deactivation revokes sessions and deactivates delegated descendants |
| GET | `/api/admin/departments` | Regional administrator | Lists the synthetic department catalog and this administrator's active service areas |
| POST | `/api/admin/departments/{department_id}/service-areas` | Regional administrator | Adds a validated department service area within the administrator's jurisdiction |
| DELETE | `/api/admin/departments/{department_id}/service-areas/{area_id}` | Creating regional administrator | Revokes an active service area; officers lose access on their next request |
| GET | `/api/admin/categories` | Regional administrator | Reads the Category Master and only in-scope current policy overrides |
| POST | `/api/admin/categories/{category_id}/policy-versions` | Regional administrator | Creates an audited, versioned jurisdiction-scoped SLA/priority/note override; Category Master safety flags are immutable |
| GET | `/api/admin/incidents` | Regional administrator | Lists incident groups only when every member case is in scope; protected-member rationale is withheld |
| GET | `/api/admin/sla-alerts` | Regional administrator | Lists SLA Rescue notifications only for authorized cases |
| GET | `/api/admin/health` | Regional administrator or auditor | Returns sanitized database/schema and integration health; no paths or credentials |
| GET | `/api/auditor/dashboard` | Auditor | In-scope read-only case metrics |
| GET | `/api/auditor/audit` | Auditor | Filtered and paginated in-scope audit events; protected reasons and staff identities are redacted |

## Group 3 innovation contracts

| Method | Endpoint | Authorization and behavior |
|---|---|---|
| POST | `/api/auth/password` | Authenticated account changes its password and revokes its existing sessions. |
| POST | `/api/auth/recovery-code` | Authenticated account issues a short-lived single-use recovery code; the raw code is shown once. |
| POST | `/api/auth/recover` | Unauthenticated recovery consumes a valid code once, changes the password and revokes sessions; it does not disclose account existence or staff identity. |
| POST | `/api/auth/staff/{target}/authorize-recovery` | Current regional administrator explicitly authorizes controlled staff recovery. |
| GET/DELETE | `/api/auth/sessions`, `/api/auth/sessions/{sid}` | Authenticated account lists or revokes its own sessions. |
| POST | `/api/private-evidence/cases/{gid}` | Owning citizen or authorized staff uploads a validated private evidence version; returns metadata and a versioned SHA-256 digest only. |
| GET | `/api/private-evidence/{eid}/versions/{version}` | Owner or authorized staff retrieves an exact private evidence version; unauthorized and corrupted retrieval fail safely. |
| POST | `/api/setu/sync` | Authenticated citizen submits stable offline operation identifiers atomically; repeated operations return their original receipt and business effect is not duplicated. |
| GET | `/api/setu/drafts/{draft_id}` | Authenticated citizen reads a Setu-linked canonical draft it owns. |
| GET | `/api/setu/receipts/{operation_id}` | Owning citizen retrieves the persisted Setu batch outcome or lost-response result. |
| POST | `/api/saathi/consents` | Represented citizen grants a bounded, expiring assisted-draft consent. |
| GET/DELETE | `/api/saathi/consents/{cid}` | Citizen reads or revokes a consent; only the represented citizen may use final confirmation. |
| POST | `/api/saathi/consents/{cid}/draft` | Authorized helper performs clarification/draft actions only; confirmation remains denied to the helper. |
| GET | `/api/saathi/consent-text` | Public local | Returns the versioned English, Hindi, and Marathi Saathi consent strings; grants no consent. |
| GET | `/api/trust/cases/{gid}` | Authorized officer, administrator or auditor retrieves policy certificates and sanitized decision records for an in-scope case. |
| POST | `/api/research/policy-simulation` | Authorized regional administrator runs an immutable shadow policy scenario; it does not mutate a case. |
| GET | `/api/research/cases/{gid}/replay` | Authorized actor retrieves a safe replay of persisted case transitions without changing state. |
| POST | `/api/officer/grievances/{gid}/approve-verified-resolution` | Explicitly delegated protected-case reviewer or regional administrator completes mandatory ProofLock verification without automatically closing outside the deterministic policy path. |

Private evidence supports restart-persistent versioning, SHA-256 integrity metadata and private storage. Setu operations use optimistic versions and canonical grievance mutations. Saathi consent grants expire, revoke and are attributed; the helper may draft but cannot impersonate citizen confirmation. Trust Trail records remain metadata-only and do not publish raw complaint text or private evidence.

## Request / response contract

`POST /api/intake/draft` includes advisory-only `llm_advisory.category_output_status`.
For a parsed local model response, the value is `valid`, `abstained`, `missing`,
`invalid_identifier`, `invalid_type`, or `invalid_json`. It never exposes an
unvalidated category value; it is `null` when no local response was parsed.
`valid` is not policy authorization: the Category Master and deterministic
workflow remain authoritative, and citizens must explicitly confirm a server
draft before routing.

Create draft:
```json
{"description":"The water supply pipe has been leaking for several days.","category_id":"C003","broad_location":"Adibatti","district_code":"527","subdistrict_code":"5436","locality_code":"VILLAGE:597533"}
```
Response (IDs and tracking secrets are randomly generated):
```json
{"grievance_id":"NIV-...","citizen_token":"SECRET_PRIVATE_TOKEN","status":"DRAFT","next_step":"Citizen confirmation required before routing.","jurisdiction_status":"UNRESOLVED"}
```
The response also includes the citizen-selected `category_id`,
server-derived `effective_category_id`, and `protected_disclosure_review`.
The selected category remains the citizen's choice; it is not model confidence.
The server uses the Category Master and deterministic multilingual safety
signals to flag a detected or unresolved protected disclosure. Such a draft is
preserved for restricted human review after confirmation, without routine
assignment or mock dispatch. These language signals are a conservative
defense-in-depth measure, not universal semantic understanding.
`jurisdiction_status` is `RESOLVED` or `UNRESOLVED`. Unresolved/invalid identifiers, or an unavailable geography reference, are not guessed: confirmation remains in `HUMAN_REVIEW` with no work order. A citizen may supply validated incident-location identifiers while the draft is editable; after confirmation, only an unresolved case's location may be edited, and it still requires explicit staff review.

The optional `workflow_thread_id` on `POST /api/grievances` links a draft to a paused `POST /api/intake/draft` LangGraph checkpoint. The thread must exist, still await citizen confirmation, and match the submitted description and broad location. The intake response's `graph_execution.thread_id` is an opaque correlation identifier, not authorization or proof of consent. Only the authenticated owner's or verified tracking-token holder's `POST /api/grievances/{gid}/confirm` resumes the linked graph after deterministic routing is persisted. Agent graph requests cannot submit a confirmation event or perform grievance/work-order mutations. Linked confirmation responses include sanitized `workflow_execution` status and audit-node names; operational persistence remains authoritative if advisory graph continuation reports an error.
Confirm:
```json
{"citizen_token":"SECRET_PRIVATE_TOKEN"}
```
An authenticated owner may confirm with an empty body; anonymous legacy cases must continue to provide `citizen_token`. Citizen tracking uses `X-Citizen-Token` header; **do not put tokens in URL query parameters, logs or public screenshots**.
When the case was created by an authenticated citizen account, that same account session proves ownership for confirm, tracking, and feedback. A tracking token cannot override a different account owner. For legacy unowned records, continue to use the tracking token.

Feedback:
```json
{"citizen_token":"SECRET_PRIVATE_TOKEN","fixed":false,"note":"Water is still unavailable."}
```
Authenticated account owners may omit `citizen_token`. `resolution` may be `resolved`, `partial`, or `not_resolved`; legacy `fixed=true/false` remains supported. `partial` records `PARTIALLY_RESOLVED`, requires a human-approved corrective workflow and a later citizen confirmation, and cannot be auto-closed. `CLOSED` means the deterministic policy accepted an explicit citizen confirmation; it is not proof of objective physical resolution.

Evidence metadata accepts `idempotency_key`, `evidence_type` (`text`, `photo`, `document`, `audio`, `other`), and a bounded `caption`. Private binary evidence is available only through `/api/private-evidence/cases/{gid}` and `/api/private-evidence/{eid}/versions/{version}`: WAV, PNG, JPEG and PDF formats are signature and filename validated, SHA-256 hashed, quota bounded and versioned in private local storage. Public responses never expose binary content or private evidence paths.

Regional administrators may delegate protected review only to an active officer or regional administrator role they are authorized to provision. The delegation is validated against the grantor's and reviewer's explicit scopes resolved by the configured geography source, cannot be granted to oneself, and is auditable/revocable. It grants only protected review, dispute-clearance, and completion-assertion actions in that scope; it never grants auditor mutations or automatic closure. The review context omits account identity; identity-hiding complaint text is withheld.

Operational requests use `Authorization: Bearer <access_token>`. `X-Demo-Admin-Key` is not an authorization mechanism; requests that rely on it are unauthenticated.

The current generated OpenAPI has no `components.securitySchemes`, root `security`,
or per-operation `security` entries. This is a documentation gap, not an
authorization bypass: protected handlers still validate bearer sessions at
runtime. Clients must send `Authorization: Bearer <access_token>` as described
above; Swagger UI currently does not advertise or enforce that requirement.

## Case Memory and retrieval (M1)

The officer workbench, `/api/officer/case-memory/{gid}`, citizen intake recommendations, and the authorized `get_case_status` agent action use the shared retrieval service. With the cached local `intfloat/multilingual-e5-small` model available, it combines E5 dense similarity and Unicode-aware BM25 using reciprocal-rank fusion. The current development thresholds are cosine `0.84` and BM25 `4.0`; they were checked against eight hand-authored category fixtures and two out-of-scope smoke queries only, so are not production-calibrated. If local E5 is disabled or unavailable, the service returns thresholded BM25-only results with `is_semantic_rag=false` and an explicit fallback reason; it never labels lexical retrieval as semantic.

Supporting-case items expose only historical grievance ID, category/status metadata, rank `score`/`rrf_score`, nullable `dense_score` and `bm25_score`, retrieval `basis`, and a short explanation. BM25-only evidence never becomes a category-confidence value; the classifier abstains without a dense score. Complaint and resolution text are not returned. Response `stats` omit local cache paths. Category filters use Category Master IDs; case-memory operational results also apply the case's exact stored incident-location filter. An unresolved or absent case location produces no geographic matches. Protected history is excluded before indexing and again defensively at the officer route. Scores describe ranking only, not outcome quality, duplicate certainty, or policy authorization.

## RootCause Radar incident candidates (M5)

`GET /api/officer/insights` excludes protected cases before incident analysis and returns `incident_candidates` plus `incident_analysis` mode/status metadata. A candidate requires the same Category Master category, a matching validated locality or subdistrict within the same district, timestamps within 72 hours, and a multilingual E5 query-to-passage similarity threshold (0.86 for a locality match; 0.91 for a shared subdistrict). Missing geography, timestamp, description, or E5 availability fails closed without proposing a group. Results expose individual grievance IDs, unique candidate IDs, evidence dimensions, an explainable uncalibrated score, and urgency reasons from case state/SLA deadlines. The score is not a probability or proof of a shared cause. Candidate groups are for human review only: they never merge tickets, change individual status, or auto-close cases. The analysis is capped at 250 eligible cases per request and sets `truncated=true` when the cap is reached.

## SLA Rescue baseline (M6)

`GET /api/officer/insights` computes read-only SLA summaries; it does not create notifications or audit events. Alerts use the persisted configured `due_at` and are surfaced within 24 hours of deadline or after breach. `POST /api/officer/sla/scan` and the local scheduled scanner persist idempotent `sla_rescue` notifications keyed by grievance, severity, and due date. Alert fields include a deterministic 0–100 heuristic risk score, named reasons, uncertainty markers, historical per-category median/sample count, and caller-scoped workload, 90-day same-category/locality recurrence, and persisted department-transfer loop counts. Scores are not calibrated probabilities or trained predictions; operational outcomes and no-data cases remain explicitly identified.

## Error semantics and failure rules

### Confirmation boundary on operational routes

| Route | Before citizen confirmation |
|---|---|
| `POST /api/intake/draft` and `POST /api/intake/clarify` | Return a recommendation. An ambiguous complaint can require further clarification. |
| `POST /api/agent/graph/run` | An authorized staff session can preview the workflow. An HTTP confirmation event with `confirmed: true` returns 403. The citizen confirms their server draft through its token-verified confirm route. |
| `POST /api/incident-members` and staff `POST /api/notifications` | A request targeting a server draft returns 409, including for an authorized regional administrator. |

- 401: missing or invalid account session on authenticated routes.
- 403: invalid legacy tracking credential, role denial, out-of-scope resource, or protected-case general memory search forbidden.
- 404: unknown case/work order; cross-scope incident-group lookups may also return 404 to avoid confirming group existence.
- 409: duplicate confirm, already completed work, invalid current state.
- 422: unknown category or invalid request body. Do not infer/force a category and create a live case on uncertain AI output.
- No "success" UI without confirmed server response; local offline drafts never have an official ID.
- Two copies of the same complaint should not be merged. Repeated work-order dispatch is idempotent.
- If services fail, show retry/manual review rather than fabricating results.
- Citizen-facing private responses use `Cache-Control: no-store`; account history and evidence are never cross-account collections.

## Geographic reference API (`/geography`)

Read-only reference endpoints backed by the generated synthetic Nanded demo snapshot when `NATIONAL_DB_PATH` is unset. The snapshot is generated from the repository fixture by `python scripts/build_demo_geography.py` (also generated at backend startup if absent); it is not official geography or nationwide coverage. `NATIONAL_DB_PATH`, when present, is an explicit operator-controlled override. Connections use SQLite `mode=ro&immutable=1` plus `PRAGMA query_only=ON`; the API never writes to either dataset. A missing, empty, unreadable, or incompatible explicit override returns `503` and never falls back to demo data.

`GET /health` reports geography `mode` (`synthetic_demo` or `operator_override`), `scope`, `connection_status`, `read_only`, and required table count. `operator_supplied` scope does not itself assert nationwide coverage. The synthetic snapshot contains all 10 runtime geography tables and only synthetic identifiers/records.

Schema validation checks the ten tables and columns required by runtime queries. In particular, `pincode_mappings.active` is not required: the authorized full-dataset schema does not provide it, and pincode endpoints do not filter on it. This compatibility does not relax active checks on hierarchy records, locality-district mappings, quarantine registry entries, or authorization scopes.

Stable identifiers are `geo_id` (numeric reference key) and the entity business code (`official_code`, `district_code`, `subdistrict_code`, `locality_code`, `ward_code`, `pri_code`, `village_code`, `pincode`). Codes are scoped to their entity type. Lists and searches accept `page` (>= 1) and `limit` (1..100, default 50) and include:

```json
{"pagination": {"page": 1, "limit": 50, "total": 0, "returned": 0, "pages": 0}}
```

| Method | Path | Notes |
|---|---|---|
| GET | `/geography/regions` | List active regions. |
| GET | `/geography/regions/{region_code}` | Region by `official_code`, `iso_code` or `geo_id`. |
| GET | `/geography/districts` | Districts with region context. |
| GET | `/geography/districts/{district_code}` | District detail. |
| GET | `/geography/states/{state_code}/districts` | Districts in a region. |
| GET | `/geography/subdistricts` | Taluks with district and region context. |
| GET | `/geography/subdistricts/{subdistrict_code}` | Taluk detail. |
| GET | `/geography/states/{state_code}/subdistricts` | Taluks in a region. |
| GET | `/geography/districts/{district_code}/subdistricts` | Taluks within a district. |
| GET | `/geography/localities` | Localities. |
| GET | `/geography/localities/{locality_code}` | Locality detail. |
| GET | `/geography/states/{state_code}/localities` | Localities in a region. |
| GET | `/geography/subdistricts/{subdistrict_code}/localities` | Localities within a taluk. |
| GET | `/geography/municipalities` | ULB localities (`area_type` `ULB_*`); optional `district_code`. |
| GET | `/geography/ulb-wards` | Optional `ward_code` prefix and `locality_geo_id`. |
| GET | `/geography/ulb-wards/{ward_code}` | Ward detail. |
| GET | `/geography/pri-bodies` | Optional `pri_code`, `district_code`, `parent_pri_code`. |
| GET | `/geography/pri-bodies/{pri_code}` | PRI detail. |
| GET | `/geography/village-mappings` | Optional `village_code`, `pri_code`. |
| GET | `/geography/village-mappings/{village_code}` | Paginated mappings for a village. |
| GET | `/geography/pin-mappings` | Optional 1-6 digit `pincode` prefix. |
| GET | `/geography/pin-mappings/{pincode}` | Exactly six digits; paginated mappings. |
| GET | `/geography/search` | `query` 1..120 chars; optional `entity_type` = `region`, `district`, `subdistrict`, `locality`. |
| GET | `/geography/hierarchy/{location}` | Exact name/code lookup; optional `entity_type`. |
| POST | `/geography/validate-incident-location` | Query params `district_code`, optional `locality_code`. |

Most list routes return `{<key>: [...], pagination}` and detail routes return the entity object; PIN and village-mapping details return the paginated wrapper. `search` returns `results` plus `pagination`.

`hierarchy` returns `resolution: "resolved"` with a `region > district > subdistrict > locality` chain, or HTTP 200 with `resolution: "ambiguous"` / `"empty_page"` and `results` when it cannot identify exactly one match. It never guesses a parent. Missing locations return 404.

`validate-incident-location` is advisory and always returns HTTP 200. It reports `valid`, `operationally_authorized` (always `false`), `supporting_records`, and a `reason` such as `ADMINISTRATIVE_MATCH`, `UNKNOWN_LOCATION`, `QUARANTINED`, or `DISTRICT_UNRESOLVED_OR_MISMATCH`. It must not be used as authorization to act.

Errors: 404 for unknown entity codes or locations, 422 for invalid pagination or search/PIN input on the routes that accept them, and 503 when the snapshot is unavailable.

## Planned additions (NOT IMPLEMENTED)

`/api/intake/structure`, `/api/incident-groups/review`, `/api/notifications/outbox`, `/api/observability/traces`, `/api/evidence/upload` have no active route. Design them as reviewed additions; they must not silently replace current endpoints. `/api/voice/transcribe` and `/api/agent/run` are existing routes, not planned additions. The client adapters under `frontend/lib/` should remain compatible with this contract.

## Local voice transcription and observability (Task 4F)

`POST /api/voice/transcribe` accepts multipart form data with `audio`, explicit `consent=true`, and `language` (`en`, `hi`, `mr`, or `auto`). Uploads are limited to 10 MB and 120 seconds; if duration cannot be verified, files over 5 MB are rejected. The uploaded file is temporary and is removed when request processing ends. The response includes an editable transcript and `needs_review=true`; it never creates or confirms a grievance.

Voice inference uses `faster-whisper` on CPU with cached model files only. A model size such as `small` is resolved using Hugging Face `local_files_only`; an incomplete cache is usable only when the required config, model, tokenizer, and vocabulary files are present in one snapshot. Missing/invalid local files return an explicit `MODEL_UNAVAILABLE` manual-entry fallback. No model download or external transcription provider is used. Transcript accuracy is not claimed without labeled, genuine language-specific recordings.

Setting `NIVARAN_TRACE_DIR` enables sanitized local JSONL traces and graph audit JSON exports. Optional Langfuse export is implemented when `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` are configured; it is not configured in the default environment. Normal application traces remain private. Public sharing is limited to an explicitly marked synthetic smoke observation and requires `LANGFUSE_TRACE_PUBLIC=1`. This does not yet correlate every step of a multi-request lifecycle into one end-to-end trace; no public trace URL is currently verified.

## Account authentication (Task 2B)

These account endpoints authenticate identities and return only the authenticated account's own profile. Operational access is enforced by the centralized regional authorization rules below. Existing tracking credentials continue to use `citizen_token` and `X-Citizen-Token`; account sessions use only the `Authorization: Bearer <access_token>` header.

| Method | Endpoint | Who | Behavior |
|---|---|---|---|
| POST | `/api/auth/register` | Public | Creates a citizen account and an authenticated session. Role/department fields are rejected. |
| POST | `/api/auth/login` | Public | Verifies Argon2id credentials and issues a bearer session. |
| POST | `/api/auth/logout` | Authenticated | Revokes the presented bearer session; returns 204. |
| POST | `/api/auth/password` | Authenticated | Verifies the current password, changes it, and revokes all active sessions; caller must log in again. |
| GET | `/api/auth/sessions` | Authenticated | Lists the caller's active session IDs, creation times, and expirations only. |
| DELETE | `/api/auth/sessions/{sid}` | Authenticated | Revokes only a session belonging to the caller. |
| POST | `/api/auth/recovery-code` | Authenticated | Issues a single-use recovery code, valid for 30 days; returned once. Staff recovery requires regional administrator authorization. |
| POST | `/api/auth/recover` | Public with recovery code | Changes the password and revokes all active sessions; recovery response does not disclose account identity. |
| POST | `/api/auth/staff/{target}/authorize-recovery` | Regional administrator | Authorizes eligible staff recovery for 15 minutes within delegated scope. |
| GET | `/api/auth/me` | Authenticated | Returns the account's own profile and dashboard-routing metadata. |
| PATCH | `/api/auth/me` | Authenticated | Updates only the caller's profile. |
| POST | `/api/auth/bootstrap-admin` | Bootstrap secret | Creates the first `regional_admin` once; disabled unless configured. |
| POST | `/api/auth/staff` | `regional_admin` session | Creates an `officer`, `regional_admin`, or `auditor`; no public staff registration or session issuance. |

Registration accepts `username`, `email`, `password` (12–128 characters), optional `display_name`, `preferred_language` (`en`, `hi`, `mr`), and optional profile `district_code`, `subdistrict_code`, and `locality_code`. Public registration always assigns `citizen`; role and department selection are not accepted. Staff provisioning additionally requires an explicit `role` and an `authorized_region_code`, `authorized_district_code`, `authorized_subdistrict_code`, or `authorized_locality_code`; officers require a valid `department_assignment`. A regional administrator may provision only delegated roles and scopes within its own assignment and staff limit. Duplicate username/email returns 409. Unknown or parent-mismatched geographic codes return 422; if the configured read-only geography source is unavailable while validating a supplied location, the request returns 503. The synthetic demo identifiers validate only against the synthetic demo fixture and are not official jurisdiction proof.

Successful registration/login/bootstrap returns:
```json
{
  "access_token": "high-entropy-session-secret",
  "token_type": "bearer",
  "expires_at": "UTC timestamp",
  "user": {
    "user_id": 1,
    "username": "citizen01",
    "email": "citizen@example.test",
    "role": "citizen",
    "is_active": true,
    "department_assignment": null,
    "profile": {
      "display_name": null,
      "preferred_language": "en",
      "district_code": null,
      "subdistrict_code": null,
      "locality_code": null
    },
    "role_metadata": {
      "dashboard": "citizen",
      "permissions": ["dashboard.citizen"],
      "permission_scope": "server_enforced_role_and_resource_authorization",
      "operational_authorization_enforced": true
    }
  }
}
```

Send the access token as a bearer token. Sessions expire after seven days; logout revokes the current session, while password changes and recovery revoke every active session for the account. Session secrets are random and only their SHA-256 digests are stored. Login attempts are limited to five per normalized identifier/client-IP pair and 30 per client IP in a 15-minute window; excess requests return 429 with `Retry-After`. Missing/invalid credentials return 401; missing/wrong bootstrap authorization returns 403 (or 503 when bootstrap is not configured); an already provisioned initial administrator returns 409.

Successful staff provisioning returns the new user's role/profile metadata and a message requiring that staff member to log in. It deliberately does not return a bearer token for the provisioned account to the administrator. `/api/auth/me` reports active protected-review delegation scopes and the informational `case.review.protected_jurisdiction` permission when present; server-side resource checks remain authoritative.

The browser API uses bearer headers, not authentication cookies, so cookie-based CSRF does not apply. Clients must not send account bearer tokens in URLs or store them in logs; avoid persistent browser storage where practical because XSS can steal bearer credentials. Use TLS for any remotely reachable deployment. `NIVARAN_AUTH_BOOTSTRAP_TOKEN` must be a randomly generated value of at least 32 characters and has no default. Bootstrap can run only while no regional administrator exists. Role metadata supports dashboard routing; actual operational access is checked on every protected request.

## Regional administration and auditor governance (Task 3C)

Governance tables are installed by a separate repeatable additive migration. A regional administrator can create service-area boundaries only inside their validated assignment. Once a department has service-area configuration, officers in that department can access only cases inside an active configured area; a revoked or fully deactivated set of areas grants no access. Officer provisioning and administrator reassignment apply the same intersection checks.

Staff management is limited to direct reports and cannot expand the acting administrator's delegated roles or staff limit. Deactivating a regional administrator also deactivates and revokes sessions for that administrator's provisioned descendants; reactivation is explicit per account. Auditors may inspect in-scope sanitized cases and audit events but cannot mutate operational or governance state.

Regional policy versions may change only SLA days, default priority, and policy note. They are scoped to validated geography, versioned per category/scope, and audit logged. The sensitive, identity-hiding, auto-resolution, and responsible-department values always come from Category Master. A citizen or agent confirmation captures the effective policy version and values in an immutable per-grievance snapshot; later versions do not change existing due dates or historical policy decisions. Unresolved incident geography is never used to select a scoped override.

## Centralized regional authorization (Task 2C)

Protected operational routes and staff agent/business actions require an authenticated bearer session. Citizen agent workflow actions retain the authorized account-session or legacy tracking-token rules. The former `X-Demo-Admin-Key` header never grants access. Authorization is deny-by-default:

- Citizen account sessions can read and mutate only cases owned by that account. A legacy tracking token remains valid for unowned legacy cases, but cannot override a different account owner.
- Staff access requires an explicit authorized geography. Incident location, resolved against the configured read-only geography source, determines operational scope; profile/residence, free-text `broad_location`, and unresolved identifiers do not grant access. The default synthetic demo identifiers are not proof of real-world jurisdiction.
- Officers additionally require a matching department assignment. Regional administrators are limited to their explicitly assigned jurisdiction and delegated staff provisioning limits.
- Auditors can read in-scope cases and sanitized protected-case views, but cannot perform operational mutations. Protected or identity-hiding cases are denied to officers and regional administrators unless an active, explicit protected-review delegation covers the case; protected cases remain excluded from general case-memory retrieval.
- Delegated protected reviewers may use only the protected-review context, human review/dispute-clearance, and completion-assertion operations in the delegated jurisdiction. Delegation does not enable automatic closure or ordinary case-memory access.
- The officer queue returns a stable page/limit/total object and applies filters only after resource authorization. Search does not inspect protected complaint text. Protected/identity-hiding locality is redacted for non-review viewers; queue work orders use an explicit response allowlist, never expose `idempotency_key`, and omit `completion_note` for protected cases. Workbench AI output is retrieval-assisted and advisory-only; its policy summary is deterministic and authoritative policy remains server-side.
- Work-order assignments, transfer history, completion evidence captions, corrective actions, incident status changes, and notification acknowledgements are persisted and audited. Evidence is metadata-only; officer completion remains an assertion and does not replace citizen confirmation.
- Queue, audit, insights, notification, incident, evidence, and agent/business-tool operations apply the same case-level checks; collection responses are filtered to authorized cases. Mutations also enforce valid workflow state and the deterministic policy/ProofLock boundary.

These controls provide explicit regional and department scoping, not a claim of complete cross-jurisdiction authorization for every future integration. The configured geography service validates identifiers; the default is synthetic Nanded demo data, while an operator may explicitly configure an authorized dataset. A missing, ambiguous, or unresolved scope fails closed.

Authentication tables are created by the repeatable additive `auth_schema_migrations` migration on application startup. It does not rebuild or rewrite existing grievance tables or tracking tokens. An incompatible pre-existing authentication table is rejected explicitly instead of being overwritten.

Draft creation, editing and confirmation preserve a legitimate complaint when a protected disclosure conflicts with the citizen-selected category. The server persists the selected `category_id` separately from the `effective_category_id` and `protected_disclosure_review` decision; the citizen's selection is not treated as model confidence. A detected or meaningfully uncertain conflict is retained as a draft and, after explicit citizen confirmation, enters `HUMAN_REVIEW` without ordinary assignment, work-order creation, or mock dispatch. The citizen can inspect the resulting status and safe review reason. These deterministic multilingual signals are conservative defense in depth, not universal semantic understanding.

Geography is resolved by the shared server-side boundary at filing and edit time, revalidated at confirmation and before corrective work creation. Inactive, mismatched, quarantined, or unresolved geography cannot authorize routine routing. A confirmed case with an invalid or quarantined location is retained for human review and receives no routine work order. The geography validation endpoint and all filing adapters use the same routing eligibility rules.

Administrator bootstrap has a separate per-client attempt budget. The sixth attempt within the 15-minute window receives 429 and a Retry-After header.

POST requests under `/api/intake/` and `/api/agent/` accept at most 128 KiB per request body. Larger bodies receive 413 before JSON parsing.

### Notification recipients and citizen history search

The citizen history page uses authenticated GET /api/grievances/search for text searches. The server scopes the rows to the caller and filters before pagination. Empty searches use the existing citizen history route.

GET /api/notifications returns case-scoped citizen_portal records to citizens. Officer and regional administrator feeds omit citizen_portal. Auditors may inspect notifications for authorized cases. POST /api/notifications/{notification_id}/acknowledge accepts the owning citizen for citizen_portal and authorized operational staff for sla_rescue. The officer-specific acknowledgment route applies the same channel rule and requires an officer or regional administrator. Auditors receive 403 on both mutations. Other channels are read-only through these endpoints.

Acknowledgment state belongs to the notification. The first authorized caller records the action. The same caller can retry idempotently. A different eligible operational user receives 409 after the alert has been acknowledged.

The authenticated owning citizen receives repair_evidence (work-order ID, evidence ID, type, caption and timestamp) and repair_files (work-order ID, evidence ID and immutable version) in the grievance detail response. The tracking page retrieves file bytes through the existing authenticated private-evidence version route. Legacy tracking does not enumerate private attachments. The officer queue returns is_assigned and is_assigned_to_me for operational staff. The dashboard count excludes citizen inbox updates.

### Routine dispatch audit

The existing citizen confirmation transaction records AI_SYSTEM / ROUTINE_DISPATCH
with WORK_ORDER_VERIFIED for an eligible new initial work order after checking
the stored jurisdiction and mapped department. The event describes local dispatch
only. It contains no complaint text. Conflicting readback rejects confirmation
with 409 and rolls back the draft transition. Exhausted transient dispatch retries
return 503. A repeat after committed confirmation retains the existing 409 behavior.
No new endpoint, body field or database migration is required.

The existing structured extraction string list can include explicit short
duration and household-count phrases. Multiple conflicting quantities produce
a clarification question. These hints never populate geographic scope or
authorize action. Trust Trail actor_role now preserves AI_SYSTEM for routine
dispatch. The audit includes the verified work order ID under the existing
case access rules.

## Disclosure holds

A protected_disclosure_review hold applies even if the selected category is routine. Staff queue and workbench results mask protected landmarks, including for delegated reviewers. Regional records suppress protected locality and exclude it from search. Auditor summaries withhold the original held description.

## Optional synthetic routing correction

`POST /api/grievances/{gid}/confirm` accepts an optional strict boolean
`simulate_routing_correction`. Default false preserves ordinary dispatch. The
direct citizen confirmation must pass the existing ownership, sufficiency,
Category Master, protection and geography checks. The action supports only
citizen-selected “Complaint routed to wrong department” cases with an exact
supported single-issue description and no required officer evidence types.
An example is “My complaint was routed to the wrong department.” An unsupported
request follows ordinary routing or review and has no simulated receipt.

A successful correction returns `simulated_service=SIMULATED_ROUTING_VERIFIED`
and `status=AWAITING_CITIZEN`. The local mock queue moves from MISROUTED to
the policy department. The additive SQLite table `simulated_routing_v1` stores
the order key, prior and current queue and verification timestamp. Writes,
assertion deadline and AI_SYSTEM audit are transactional. No external dispatch
or physical repair occurs. A repeated confirmation returns the existing 409.
SQLite busy/locked errors allow at most three attempts within confirmation.

The service leaves `officer_verified=0`. Only this verified simulated order
can supply an alternative to officer evidence during citizen feedback. The
backend rechecks the stored receipt, order, assertion actor and policy. The
citizen still decides whether to accept or dispute. All physical work and
corrective orders continue to require the ordinary evidence workflow.

## Model and case-memory compatibility

No new endpoint or required request field. Health adds
`capabilities.advisory.provider`, `external_grievance_inference` in that
object and `enabled` and `loaded` under `capabilities.semantic_rag`.
Legacy dependency flags do not prove successful inference or trace receipt.
The optional private classifier reports mode `local_classifier`. It can
suggest a category or abstain. The default remains disabled with local
deterministic intake. Hosted model trials have no application endpoint.

Officer case-memory supporting cases may include `resolution_signals`, an
array of controlled terms present in the historical resolution of a closed
or resolved synthetic case. An empty list indicates no such supported terms.
No historical narrative or identity is returned. Direct confirmation can
return the existing human review state with reason `CLARIFICATION_REQUIRED`
for incompatible claims, conflicting quantities or instruction overrides.

### Staff redaction for historical incidents

A staff review grant does not authorize reading unrelated incidents. For an accessible incident, protected member descriptions and locations remain masked even when the caller has separate review privileges. The group rationale is replaced by `[PROTECTED_INCIDENT_RATIONALE_WITHHELD]` when any member is protected. The queue, review context and workbench withhold sensitive-only description text. These restrictions preserve existing field types and paths.
