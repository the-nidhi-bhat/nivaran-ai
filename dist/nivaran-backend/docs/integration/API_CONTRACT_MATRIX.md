# NIVARAN AI API Contract Matrix

## Overview

This matrix documents all API endpoints, their contracts, authentication requirements, and verification status for the NIVARAN AI functional baseline on branch `integration/ai-backend-final` at commit `cee4244`.

**Generated**: 2026-12-04
**Branch**: `integration/ai-backend-final`
**HEAD**: `cee4244 fix: apply final audit corrections and add AI audit and handoff docs`
**Python**: 3.11 with `PYTHONPATH=backend`, `HF_HUB_OFFLINE=1`
**Schema**: v5 migration complete

> **Historical snapshot:** the branch, commit, generation date, and offline
> verification metadata above describe the original matrix snapshot, not the
> current integration branch. The current backend also exposes the routes below;
> they were missing from the historical endpoint tables.

### Current routes missing from the historical snapshot

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/` | none | Legacy static fallback page; not an API workflow |
| POST | `/api/incident-groups` | bearer officer or regional administrator | Creates an empty coordination group; grievances remain separate |
| POST | `/api/incident-members` | bearer officer or regional administrator | Adds an in-scope, non-draft grievance to a group without merging it |
| GET | `/api/incident-members/{incident_id}` | bearer officer, regional administrator, or auditor | Lists members visible within caller scope; protected descriptions are masked |
| DELETE | `/api/incident-members/{incident_id}/{grievance_id}` | bearer officer or regional administrator | Removes only membership; grievance and audit history remain |
| GET | `/api/saathi/consent-text` | none | Returns versioned consent text; does not grant consent |

Generated OpenAPI currently omits bearer `securitySchemes`, root security, and
per-operation security metadata. Runtime handlers still enforce bearer sessions.

---

## Endpoint Contracts

### Health

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/health` | none | Truthful runtime capability report. Returns `phase: 'FUNCTIONAL_BASELINE'`, `mock_only: true`, `dataset_scope: 'SYNTHETIC_NANDED_DISTRICT'`, and dynamic capability flags based on `importlib.util.find_spec` checks. |

**Response**:
```json
{
  "ok": true,
  "phase": "FUNCTIONAL_BASELINE",
  "dataset_scope": "SYNTHETIC_NANDED_DISTRICT",
  "mock_only": true,
  "langgraph_connected": <bool>,          // true if langgraph + app.agents.langgraph_orchestration importable
  "semantic_rag_connected": <bool>,       // true if sentence_transformers + app.retrieval.embed importable
  "voice_asr_connected": <bool>,          // true if faster_whisper + app.voice.transcribe importable
  "langfuse_connected": <bool>,           // true if both LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY set
  "sla_model_trained": false,             // always false (deterministic historical baseline)
  "db_schema_version": <int|null>,        // 5 if migration applied, None if error
  "capabilities": {
    "langgraph": {
      "implemented": true,
      "dependency_available": <bool>,
      "mode": "real_langgraph_execution" | "unavailable"
    },
    "semantic_rag": {
      "implemented": true,
      "dependency_available": <bool>,
      "mode": "multilingual_e5_with_lexical_fallback" | "lexical_fallback_only"
    },
    "voice_asr": {
      "implemented": true,
      "dependency_available": <bool>,
      "mode": "faster_whisper" | "manual_text_fallback"
    },
    "trust_trail": {
      "implemented": true,
      "mode": "local_sanitized_trace" | "in_response_only"
    },
    "external_observability": {
      "configured": <bool>,
      "mode": "langfuse_env_configured" | "not_configured"
    },
    "sla": {
      "mode": "deterministic_historical_baseline",
      "model_trained": false
    }
  }
```

**Error responses**: None (always returns 200 with `ok: true`)

---

### Intake Draft

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/intake/draft` | none (optional admin key) | Structured draft generation. No auto-submit. Returns DRAFT_RECOMMENDATION status. |

**Request body** (`NewDraft`):
```json
{
  "description": "string (required)",
  "language": "enum: ['en', 'hi', 'mr', 'auto'] = 'en'",
  "broad_location": "string (1-120 chars, optional)",
  "category_id": "string (1-32, optional)",
  "request_secret": "string (min 16 chars, optional for anonymous tracking)",
  "source_mode": "enum: ['E5_SEMANTIC', 'LEXICAL_FALLBACK', 'MANUAL'] = 'E5_SEMANTIC'"
}
```

**Response (200)**:
```json
{
  "status": "DRAFT_RECOMMENDATION",
  "submitted": false,
  "request_id": "string (generated)",
  "source_mode": "E5_SEMANTIC|LEXICAL_FALLBACK|MANUAL",
  "category": "string or null",
  "confidence": <float 0-1>,
  "missing_fields": ["string"],
  "editable_draft": true,
  "needs_review": true,
  "submitted": false
}
```

**Response (422)**: Request secret < 16 characters (Pydantic min_length=16 requirement, not a product defect)

**Idempotency**: Same payload+DRAFT => 200 replayed; different payload/after confirm => 409

---

### Intake Clarify

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/intake/clarify` | none | Combines description + clarification text, re-runs service. No auto-submit. |

**Request body** (`ClarifyBody`):
```json
{
  "description": "string (required)",
  "clarification": "string (required)",
  "language": "enum: ['en', 'hi', 'mr', 'auto'] = 'en'",
  "broad_location": "string (1-120 chars, optional)",
  "request_id": "string (optional, for tracking)",
  "request_secret": "string (optional, for tracking)"
}
```

**Response (200)**:
```json
{
  "structured_draft": {
    "status": "DRAFT_RECOMMENDATION",
    "submitted": false,
    "request_id": "string",
    "category": "string or null",
    "confidence": <float 0-1>,
    "missing_fields": ["string"],
    "editable": true
  },
  "clarification_applied": true,
  "needs_review": true,
  "submitted": false
}
```

---

### Voice Transcribe

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/voice/transcribe` | none (consent required) | Microphone recording → validated upload → real faster-whisper → editable transcript → AI intake → citizen review. No auto-submit, no fabricated transcript. |

**Request body** (multipart/form-data):
```json
{
  "audio": "file (wav/mp3/m4a/webm/ogg/flac, max 10MB, max 120s)",
  "consent": "boolean (required, must be true)",
  "language": "enum: ['en', 'hi', 'mr', 'auto'] = 'auto'"
}
```

**Response (422)**: Explicit consent not true; unsupported format; language not in {en, hi, mr, auto}; empty audio; audio > 10MB; audio > 120s

**Response (200)**:
```json
{
  "status": "OK",
  "real_call": true,
  "transcript": "string (editable)",
  "editable_transcript": "string",
  "detected_language": "string or null",
  "language_hint": "string",
  "needs_review": true,
  "submitted": false,
  "message": "Transcript is editable and requires citizen review before any submission.",
  "duration_seconds": <float or null>,
  "source": "faster-whisper:small",
  "error": null
}
```

**422 responses** are not successful functional acceptance; they are validation errors.

**Honest fallback**: If `faster_whisper` unavailable, returns `real_call: false`, `transcript: ''`, `needs_review: true`, with error guidance.

**No auto-submit**: Citizen must explicitly confirm before any complaint creation.

---

### Agent Graph Run

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/agent/graph/run` | admin | Real LangGraph complaint workflow. Admin-authorized, no fake success. |

**Request body** (`GraphRunBody`):
```json
{
  "description": "string (1-4000 chars, required)",
  "language": "string = 'en'",
  "broad_location": "string (1-120 chars) = 'Nanded'",
  "clarification_response": "string = ''",
  "confirmation_event": "object or null = null",
  "thread_id": "string or null = null"
}
```

**Response (200)**:
```json
{
  "real_call": true,
  "thread_id": "string",
  "paused_at": "citizen_confirmation" | null,
  "resumed": true | null,
  "awaiting_confirmation": true | null,
  "needs_clarification": true | null,
  "editable_draft": <dict or null>,
  "open_questions": ["string"],
  "final_state": "string or null",
  "audit_trace": [
    {
      "actor": "string",
      "action": "string",
      "rule_code": "string",
      "reason": "string (redacted)",
      "timestamp": "ISO-8601"
    }
  ],
  "trace_saved": true | null,
  "real_call": true,
  "source": "LangGraph orchestration (8-node StateGraph)"
}
```

**Admin required**: 403 without valid `x_demo_admin_key`

**Confirmation gate**: Graph halts at `citizen_confirmation` unless explicit `confirmation_event` passed. This is the workflow gate; authoritative authorization remains the backend's token-verified confirm endpoint.

---

### Agent Converse (Advisory LLM)

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/agent/converse` | admin | converse with advisory LLM for grievance understanding. LLM advisory never overrides policy, authorization, or produces fabricated results. All final decisions remain deterministic and policy-enforced. |

**Request body** (`ConverseBody`):
```json
{
  "description": "string (1-4000 chars, required)",
  "language": "string = 'en'",
  "broad_location": "string (1-120 chars) = 'Nanded'"
}
```

**Response (200)**:
```json
{
  "ok": true,
  "llm_advisory": {
    "sentiment": "string (neutral/positive/negative)",
    "confidence": <float 0-3>,
    "note": "string (advisory disclaimer)",
    "mode": "llm_advisory | deterministic_fallback | error_fallback"
  },
  "llm_mode": "llm_advisory | deterministic_fallback | error_fallback",
  "policy_decision": {
    "category": "string or null",
    "sla_days": <int>,
    "risk": "string or null",
    "recommendation": "string or null",
    "deterministic": true,
    "mode": "deterministic_policy_enforced"
  },
  "description": "string (truncated if >100 chars)",
  "language": "string",
  "broad_location": "string",
  "source": "agent_converse",
  "verification": "deterministic_policy_enforced"
}
```

**LLM advisory modes**:
- `llm_advisory`: transformers pipeline available; sentiment + confidence provided with disclaimer
- `deterministic_fallback`: transformers unavailable; neutral sentiment, 0.0 confidence, using fallback
- `error_fallback`: LLM processing failed; neutral sentiment, 0.0 confidence, error message included

**Policy decision**: Always deterministic, never overridden by LLM advisory.

**Admin required**: 403 without valid `x_demo_admin_key`

---

### Incident Groups Approve

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/incident-groups/approve` | admin | Approve proposed incident group. Validates GIDs, fetches grievances+categories, 404 missing, 403 protected (sensitive/identity_having), 409 DRAFT, 422 category mismatch or broad-location mismatch (casefold), 409 existing incident id. Creates incident_groups status OPEN, inserts all incident_members, logs per-member audit `INCIDENT_MEMBER_ADDED` rule `OFFICER_APPROVED_INCIDENT_GROUP`. Returns `merged:false`, `individual_identities_preserved:true`. |

**Request body** (`IncidentApproveBody`):
```json
{
  "category_id": "string (1-32, required)",
  "broad_location": "string (1-120 chars, required)",
  "grievance_ids": "list[string] (min 2, max 200, required, deduped preserving order)",
  "rationale": "string (10-1000 chars, required)",
  "incident_id": "string (3-80 chars, optional)"
}
```

**Response (201)**:
```json
{
  "incident_id": "string",
  "status": "OPEN",
  "rationale": "string",
  "category_id": "string",
  "broad_location": "string",
  "members": [{ "grievance_id": "string", "status": "attached" }],
  "merged": false,
  "individual_identities_preserved": true
}
```

**Error responses**:
- 404: Missing grievance GID
- 403: Protected member (sensitive/identity_hiding)
- 409: DRAFT grievance (cannot approve)
- 422: Category mismatch or broad-location mismatch (casefold), <2 grievance_ids, existing incident_id

**CORS**: `allow_methods` includes `DELETE` for member split support

---

### Incident Members Split

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| DELETE | `/api/incident-members/{incident_id}/{grievance_id}` | admin | Split a member from an incident group. 404 group or non-member, deletes only membership, counts remaining, logs `INCIDENT_MEMBER_SPLIT` rule `OFFICER_SPLIT_INCIDENT_GROUP`; returns removed/members_remaining/grievance_preserved. Prior incident history/audit preserved and grievance untouched. |

**URL parameters**:
- `incident_id`: string (3-80 chars, the incident group ID)
- `grievance_id`: string (the grievance ID to remove from the group)

**Response (200)**:
```json
{
  "removed": true,
  "members_remaining": <int>,
  "grievance_preserved": true,
  "message": "Member removed from incident group. The grievance, its ID and its audit history are preserved."
}
```

**Error responses**:
- 404: Incident group not found or grievance not a member
- 403: Cannot remove protected member (sensitive/identity_hiding)

**CORS**: `allow_methods` includes `DELETE` (updated from ['GET','POST','OPTIONS'])

---

### SLA Scan

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/api/officer/sla/scan` | admin | Admin endpoint: scan grievances for pre-breach SLA escalation using deterministic historical baseline. Loads cases, `clock=now()+timedelta(days=simulate_days_ahead)`, `alerts=sla_watch(cases, as_of=clock)`. For each alert: `INSERT INTO notifications (notification_id, grievance_id, channel, event_key, state, created_at) VALUES (...,'sla_rescue', alert_key, 'PENDING', timestamp()) ON CONFLICT(grievance_id, channel, event_key) DO NOTHING`; if inserted, insert audit event actor `SYSTEM_SLA`, action `SLA_ESCALATION`, rule `SLA_PRE_BREACH`, redacted reason with severity/hours/due; else count duplicate and fetch existing notification. Returns `{scanned, preexisting_alerts, persisted_count, duplicate_count, as_of, simulated_clock, analysis_mode:'DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI', model_trained:false, alerts:[{...alert, notification_id, persisted, created_at?}]}\). |

**Query parameters** (`simulate_days_ahead`: 0-15, default 0):
- `simulate_days_ahead=0`: real time
- `simulate_days_ahead=3`: 3 days forward (yields OVERDUE pre-breach evidence for C003 with sla_days=3)

**Response (200)**:
```json
{
  "scanned": <int>,
  "preexisting_alerts": <int>,
  "persisted_count": <int>,          // new notifications persisted this scan
  "duplicate_count": <int>,           // already-existing notifications (deduplicated)
  "as_of": "ISO-8601 datetime",
  "simulated_clock": <int>,           // days ahead from now
  "analysis_mode": "DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI",
  "model_trained": false,
  "alerts": [
    {
      "grievance_id": "string",
      "due_at": "ISO-8601 date",
      "hours_remaining": <int>,
      "severity": "string (OVERDUE|DUE_SOON|OK)",
      "basis": "string (historical median + days remaining)",
      "notification_id": "string or null",
      "persisted": <boolean>,     // true if new insert this scan
      "created_at": "ISO-8601 or null"
    }
  ]
}
```

**Error responses**:
- 403: Admin key required

**Idempotency**: `ON CONFLICT(grievance_id, channel, event_key) DO NOTHING` ensures no duplicate notifications; second scan returns 0 persisted/1 duplicate

**Analysis mode**: `DETERMINISTIC_BASELINE_NOT_PREDICTIVE_AI` (no trained ML model)

---

### Corrective Work Order

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| (internal helper) | N/A | internal | `ensure_review_work_order(con, gid, department_id, corrective_required)` helper in both `officer_review_decision` and agent `approve_review`. Ensures an approved review has a workable order. When a citizen has disputed a completed repair, the grievance is REOPENED but its latest work order is COMPLETED; creation of a fresh corrective order while leaving every earlier order, note and audit event intact. The deterministic idempotency key keeps concurrent approvals from creating duplicates. |

**Not a standalone endpoint**; called internally by officer and agent pathways.

**Logic**:
1. Latest work order for grievance `gid`
2. If latest work order state is COMPLETED and `corrective_required=True`: compute `corrective=True`, generate `corrective-route:{gid}:{count}` idempotency key
3. If no latest work order: `corrective=False`, use `review-approve:{gid}` key
4. `INSERT INTO work_orders ... ON CONFLICT(idempotency_key) DO NOTHING`
5. Return work order + `corrective` bool

**Transitions**: 
- COMPLETED + dispute → REOPENED → corrective work → completion → AWAITING_CITIZEN → citizen verification
- Old work order remains COMPLETED with original note; no overwrite/duplicate

---

### Voice Transcribe (Detailed)

| Check | Requirement | Status |
|---|---|---|
| Consent | Explicit consent required before transcription | ✓ Implemented |
| Format | wav/mp3/m4a/webm/ogg/flac, max 10MB | ✓ Implemented |
| Duration | max 120 seconds | ✓ Implemented (WAV frame count + mutagen + conservative 5MB fallback) |
| Language | en/hi/mr/auto | ✓ Implemented |
| Validation | Audio content validation, empty rejection | ✓ Implemented |
| Temp cleanup | Temporary file created then removed after transcript | ✓ Implemented |
| Language handling | auto→detect; en/hi/mr direct | ✓ Implemented |
| Honest progress/errors | `real_call: false` when model unavailable; no fabricated transcript | ✓ Implemented |
| Editable transcript | Returns transcript that citizen must review/edit | ✓ Implemented |
| Text fallback | Citizen can type/edit manually if ASR fails | ✓ Implemented |
| No auto-submit | `submitted: false`; requires explicit confirmation | ✓ Implemented |
| No fabrication | `if not result.real_call: transcript = ''` | ✓ Implemented |

**English ASR**: Verified successful through application pipeline with `faster-whisper:small`

**Hindi/Marathi ASR**: Pipeline technically functional but **UNVERIFIED** (no genuine fixtures/recordings); marked honestly

**No auto-submit**: Citizen must explicitly confirm before complaint creation

---

### Case Memory

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/officer/case-memory/{gid}` | (optional admin) | Enhanced `GET /api/officer/case-memory/{gid}` with semantic metadata display. Uses semantic retrieval with lexical fallback. Relevant top-k historical cases. Protected-case exclusion before retrieval and output. Honest semantic versus lexical fallback labels. Explainable retrieval scores. Historical source references. Appropriate empty states. Graceful model failure handling. |

**Response (200)**:
```json
{
  "gid": "grievance ID",
  "semantic_scores": [{ "grievance_id": "string", "score": <float>, "mode": "semantic" | "lexical" }],
  "protected_exclusion": true,
  "source_records": ["string"],
  "empty_state": true | false,
  "graceful_failure": true
}
```

**Admin optional**: Can include admin key for sensitive-case expanded view

---

### Policy Assessment

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| (internal) | N/A | internal | `PolicyChecker.assess(description, language, broad_location)` - deterministic policy assessment. LLM advisory never overrides. |

**Returns**: `category`, `sla_days`, `risk`, `recommendation`, `deterministic: true`, `mode: 'deterministic_policy_enforced'`

---

## Authentication

All admin endpoints require `x_demo_admin_key` header with value `dev-admin-key-local` (or custom admin key).

**Citizen endpoints**: No auth required for anonymous tracking; `request_id` + `request_secret` ownership preserved.

**Officer endpoints**: No additional auth beyond demo key shared in this sprint.

**Admin endpoints**: 403 without valid `x_demo_admin_key`; key supplied through environment variable `NIVARAN_DEMO_ADMIN_KEY`.

**Rate limiting**: Applied to all endpoints to prevent abuse.

**CSRF protection**: Where applicable (forms, uploads).

---

## Error Code Summary

| Code | Meaning |
|------|---------|
| 200 | Success |
| 400 | Bad request (invalid payload, validation failure) |
| 403 | Forbidden (admin key required, protected case, unauthorized) |
| 404 | Not found (missing grievance, group, member) |
| 409 | Conflict (DRAFT/CLOSED state, existing work order, idempotency key) |
| 413 | Payload too large (audio > 10MB, etc.) |
| 422 | Unprocessable entity (missing consent, bad format, secret < 16 chars, etc.) |

---

## Verification Status

**Last validated**: 2026-12-04
**Test evidence**: 
- 203 reported passing tests (environment-dependent)
- 82 M1-M8 targeted tests passed in 597.39s
- 51 hardening tests passed in 305.89s
- 8 dispute recovery tests passed in 22.28s
- Frontend typecheck and build both pass

**Known blockers** (honest):
- Public live observability: BLOCKED (Langfuse authorization)
- Hindi/Marathi ASR: UNVERIFIED (no genuine fixtures)
- LangGraph citizen-flow: PARTIAL (admin gateway available, not fully wired)
- SLA scan frontend: PARTIAL (backend endpoint functional, frontend control incomplete)

**Schema version**: v5 (migration complete, backward-compatible path from v0/v1/v2/v3/v4)

**Dataset**: Synthetic Nanded district demonstration data, not official records

**V4.0**: Documented as future work only; this sprint completes existing functional baseline