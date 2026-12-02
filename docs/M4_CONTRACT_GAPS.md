> Historical proposal from the M3 branch. For interfaces available after merging PR #6, use the [integration contract matrix](integration/API_CONTRACT_MATRIX.md).

# Backend contract gaps — Nidhi → Samruddhi

Nidhi owns AI services, orchestration, retrieval, evaluation, safe tool adapters and observability. Samruddhi owns `backend/App/main.py`, DB, authz, policy enforcement and persistence. This document specifies **exact contracts needed** for the remaining milestones. **None of these endpoints exist yet** — Nidhi's adapters call only the 13 real endpoints that do exist. Do not treat any contract below as implemented.

Auth convention that already exists: officer routes use header `X-Demo-Admin-Key` checked against env `NIVARAN_DEMO_ADMIN_KEY` (`require_admin`, main.py:80). citizen routes are token-verified. Keep these conventions.

---

## 1. M4 — escalation / department reassignment (MISSING)

No endpoint reassigns a grievance or escalates it. Needed for authorized action dispatch beyond initial routing.

```
POST /api/grievances/{gid}/escalate
Header: X-Demo-Admin-Key
Body:  { "reason_code": str, "note": str (max 1000), "target_department_id": str | null }
201 -> { "grievance_id": str, "status": "ESCALATED", "escalation_id": str,
         "actor": str, "reason_code": str, "audit_id": str }
403 -> { "detail": "forbidden" }          # bad admin key
404 -> { "detail": "grievance not found" }
409 -> { "detail": "grievance in non-escalatable state" }
```
Persistence: insert escalation row + audit event (`ESCALATION_CREATED`); idempotency via a UNIQUE key `(gid, reason_code, target_department_id)` so retries return the same escalation_id (200) rather than a duplicate.

## 2. M4/M7 — notification outbox (MISSING)

schema.sql declares `notifications` but has no read/write code.

```
POST /api/notifications/outbox
Header: X-Demo-Admin-Key
Body:  { "grievance_id": str, "channel": "mock_in_app" | "mock_email" | "mock_whatsapp",
         "recipient_ref": str,          # opaque id, NEVER raw phone/email
         "template_code": str, "payload_ref": str | null, "idempotency_key": str }
201 -> { "notification_id": str, "channel": str, "status": "QUEUED" }
200 -> { ...same... }                     # replay of idempotency_key
409 -> { "detail": "idempotency key reused with different payload" }

GET /api/notifications/outbox?grievance_id=...
Header: X-Demo-Admin-Key
200 -> { "notifications": [ { notification_id, channel, status, created_at } ] }
```
Constraint: mock channels only; never send externally (project rule). Store only opaque recipient refs.

## 3. M5 — incident group approval/rejection (MISSING)

`insights.incident_candidates(cases)` is pure (no persistence); schema.sql declares `incident_groups` / `incident_members` with no read/write code.

```
POST /api/incident-groups/review
Header: X-Demo-Admin-Key
Body:  { "candidate_key": str, "decision": "APPROVE" | "REJECT",
         "grievance_ids": [str], "rationale": str (min 10) }
201 -> { "group_id": str | null, "decision": str, "audit_id": str }
409 -> { "detail": "candidate already reviewed" }
```
Constraint: never merge or mutate member grievances — store group + members as links only, preserve every original grievance_id. `REJECT` records the decision with `group_id=null` for audit. Idempotency via UNIQUE `candidate_key`.

## 4. M6 — persisted SLA alert / escalation (MISSING)

`sla_watch(cases, as_of=)` is pure; no alert table, no persistence. Health reports `sla_model_trained: False` — deterministic baseline only, no trained model claimed.

```
POST /api/sla-alerts
Header: X-Demo-Admin-Key
Body:  { "grievance_id": str, "risk": "OVERDUE" | "DUE_SOON",
         "due_at": str, "as_of": str, "deterministic_rule": str, "idempotency_key": str }
201 -> { "alert_id": str, "status": "OPEN" }
200 -> { ...same... }                     # replay
GET  /api/sla-alerts?grievance_id=...
Header: X-Demo-Admin-Key
200 -> { "alerts": [ { alert_id, risk, due_at, as_of, status } ] }
```

## 5. M7 — trace publishing (MISSING)

Graph `audit_trace` is in-memory only. Need an opt-in sanitized trace sink.

```
POST /api/observability/traces
Header: X-Demo-Admin-Key
Body:  { "thread_id": str, "events": [ { node, action, ...safe scalar keys } ],
         "policy_rule": str, "authorization_outcome": str }
201 -> { "trace_id": str, "stored_event_count": int }
```
Constraint: server must reject events containing keys outside an allowlist (no raw description, token, PII, chain-of-thought). Nidhi sends only allowlisted scalars; Samruddhi enforces as defense in depth. Public sanitized link remains an organizer-dependent question — no link asserted.

## 6. Confidence parity (backward-compatible additive change)

`NewComplaint` currently stores `category_source='CITIZEN_SELECTED'`, `category_confidence=1.0` (main.py:116). The M2 classifier's calibrated confidence is not transmitted.

```
NewComplaint add optional fields:
  category_confidence: float | None = None
  category_source: str | None = None      # e.g. "M2_CLASSIFIER"
```
`confirm` should use the supplied confidence when present (fall back to 1.0 otherwise). Safety holds today in both paths (sensitive→HUMAN_REVIEW), but this gives exact parity between the graph's advisory gate and the authoritative backend gate.

---

Status of Nidhi work that depends on these: adapters already call only existing endpoints; when these contracts are implemented, Nidhi can wire real calls. No teammate file was edited.
