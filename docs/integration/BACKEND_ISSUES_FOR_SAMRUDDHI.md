# Backend-owned issues found during AI integration

Date: 2026-12-02
Integration branch: `integration/ai-backend-final` (HEAD `fec08b0` + uncommitted AI-side fixes)
Backend owner: Samruddhi (`backend/app/main.py`, `insights.py`, `policy.py`, `schema.sql`)

The integration branch deliberately did **not** edit these files. This document is the
minimal reproducible handoff. All probes used a temporary SQLite database and a random
`NIVARAN_DEMO_ADMIN_KEY`; no production data or external service was touched.

Run the probes with:

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe scripts\sprint_acceptance.py
```

---

## B1 — `clear_dispute` always fails (SQL placeholder count) — HIGH

**Where:** `backend/app/main.py:507-511` (INSERT), `backend/schema.sql:70-78` (7 columns).

```python
con.execute(
    'INSERT INTO audit_events (event_id, grievance_id, actor, action, rule_code, reason, created_at)'
    ' VALUES (?, ?, ?, ?, ?, ?)',
    ('NOTIF-' + uuid.uuid4().hex[:8].upper(), gid, 'AGENT', 'CLEAR_DISPUTE',
     'AGENT_CLEAR', 'Human-authorized dispute clearance')
)
```

7 named columns, 6 placeholders, 6 values. SQLite raises
`sqlite3.OperationalError: 6 values for 7 columns`; the route returns HTTP 500.
The same block also uses a `NOTIF-` prefix for an audit event ID and computes
`has_open_dispute` (`main.py:517-527`) without using it, then unconditionally returns
`dispute_cleared: True`.

**Observed:** `scripts/sprint_acceptance.py` prints
`Clear without dispute 500` and `Clear and retry [500, 500]`.

**Repro (minimal):** create/confirm a grievance, then
`POST /api/agent/run` with `X-Demo-Admin-Key` and
`{"action":"clear_dispute","payload":{"grievance_id":"<gid>"}}` → 500.

**Fix:** add the seventh `?` and pass `timestamp()`; use a non-`NOTIF-` event prefix;
verify an open `DISPUTE` exists before writing; only return `dispute_cleared: True`
after the audit row is persisted; define repeated-clearance and missing-case behaviour.

---

## B2 — `/api/agent/run` authentication fails open and the citizen-token branch is dead — HIGH

**Where:** `backend/app/main.py:343-348` and `:499-502`.

```python
admin_key_ok = (
    x_demo_admin_key == os.environ.get('NIVARAN_DEMO_ADMIN_KEY', 'test-key-not-for-production')
)
if not admin_key_ok and (not citizen_token or not verify_token(None, citizen_token)):
    raise HTTPException(403, 'Invalid agent credentials')
```

Two defects:

1. If `NIVARAN_DEMO_ADMIN_KEY` is unset, the literal `test-key-not-for-production`
   becomes an accepted admin credential. Comparison is plain `==`, not
   `hmac.compare_digest`. This differs from `require_admin()` (`main.py:148-151`),
   which rejects an empty configured key and uses a constant-time comparison.
2. `verify_token(None, citizen_token)` always raises 403 because `verify_token`
   (`main.py:97-104`) rejects a falsy row. The citizen-token branch can therefore
   never authenticate; `/api/agent/run` is admin-key-only in practice, while the
   contract says a citizen token is supported.

**Repro:** start the app with `NIVARAN_DEMO_ADMIN_KEY` unset, send
`X-Demo-Admin-Key: test-key-not-for-production` to `/api/agent/run` → accepted.
Send a valid citizen token without the admin key → 403.

**Fix:** reuse `require_admin()` (or the same fail-closed helper) for admin actions;
load the grievance row before `verify_token` and scope citizen-token actions to that
grievance; document the final authorization model.

---

## B3 — Agent `submit_feedback` bypasses the open-dispute gate — HIGH

**Where:** `backend/app/main.py:423-428`.

```python
evidence = ClosureEvidence(
    work_order_completed=...,
    officer_completion_verified=...,
    citizen_confirmed_fixed=True,
    has_unresolved_dispute=False,  # Agent-submitted; dispute state checked separately
)
```

No separate check exists. The direct citizen route (`main.py:244-274`) scans
`audit_events` for a `DISPUTE` without a later `CLEAR_DISPUTE`/`AUTO_CLOSE`, and denies
closure. The agent action hardcodes `False`, so an agent/admin call can auto-close a
case that the direct route would refuse.

**Repro:** routine case → confirm → officer completes work order → direct feedback
`fixed=false` (status `REOPENED`, `DISPUTE` audit row) → agent action
`submit_feedback` with `fixed=true` → `evaluate_auto_close` sees
`has_unresolved_dispute=False` and can return `CLOSED`.

**Observed** in `scripts/scenario_g_dispute.py`:

```
G dispute 200 REOPENED
G direct_closure_during_dispute 200 HUMAN_REVIEW
G agent_closure_during_dispute 200 CLOSED True
G final_status CLOSED
audit ['DRAFT_CREATED','POLICY_GATE','ASSIGN_OR_ESCALATE','WORK_COMPLETED',
       'DISPUTE','AUTO_CLOSE_DENIED','AUTO_CLOSE']
```

The direct route denied closure, then the agent route closed the same disputed case
and recorded both `AUTO_CLOSE_DENIED` and `AUTO_CLOSE`.

**Fix:** one shared `has_open_dispute(con, grievance_id)` helper used by both paths;
never hardcode the flag; add a regression test that the agent path is denied.

---

## B4 — Agent `complete_work_order` has no per-action admin check — MEDIUM (latent)

**Where:** `backend/app/main.py:447-466`. The direct officer route calls
`require_admin` (`main.py:286-288`); the agent action only relies on the weak
top-level check and never re-checks the admin role.

Today the citizen-token branch is dead (B2), so only an admin key can reach it. Once
B2 is fixed, this would let a citizen-token caller complete a work order.

**Fix:** require the admin credential explicitly inside this action, as the direct
route does.

---

## B5 — No authorized human-review approval/assignment transition — HIGH (integration blocker)

**Where:** `/api/agent/run` supports `confirm_complaint`, `submit_feedback`,
`complete_work_order`, `get_case_status`, `clear_dispute` (`main.py:351-535`).
There is no action to move a `HUMAN_REVIEW` case to `ASSIGNED`, nor an officer
approval endpoint. `confirm_complaint` sets `HUMAN_REVIEW` when policy requires it
(`main.py:373`) and creates no work order in that branch (`:379-384`).

**Observed:** `docs/integration/API_CONTRACT_MATRIX.md` records "no human-review
approval action found"; a protected/sensitive case remains in `HUMAN_REVIEW` with no
authorized path forward.

**Fix:** add an admin-only, audited transition
`HUMAN_REVIEW → ASSIGNED` (or an explicit `approve_review` action) that records the
reviewer, reason, and work-order creation; keep sensitive/identity-hiding cases
human-only and never auto-close them.

---

## B6 — SLA alerts leak protected case IDs — MEDIUM

**Where:** `backend/app/insights.py:40-52`; caller `backend/app/main.py:314-317`.

`sla_watch` skips only `DRAFT`, `CLOSED`, and missing `due_at`. It does not filter
`sensitive` or `identity_hiding`, although the caller already selects those columns.
`incident_candidates` (`insights.py:31`) does filter them, and the officer queue
(`main.py:280`) and case-memory paths mask protected records.

**Repro:** confirm a sensitive/identity-hiding grievance with a due date, call
`GET /api/officer/insights` with an admin key, observe its ID in `sla_alerts`.

**Observed** in `scripts/scenario_b_sensitive.py` (category `C010`):
`B in_incident_candidates False in_sla_alerts True` — the protected case is correctly
excluded from incident grouping but its ID leaks through the SLA alert.

**Fix:** skip `case['sensitive']` / `case['identity_hiding']` in `sla_watch`, matching
`incident_candidates`; add a test.

---

## B7 — Notification/outbox retries create duplicate rows — MEDIUM

**Where:** `backend/schema.sql:85` (`notifications` has no unique event key);
notification producer in `backend/app/main.py`.

**Observed:** `scripts/sprint_acceptance.py` posts the same notification twice and
prints `outbox rows on retry 2`. The API returns 201 both times.

**Impact:** retries are not idempotent; an SLA/escalation worker could emit duplicate
alerts. This blocks the "deduplicated alert/outbox" acceptance criterion.

**Fix:** add a transactionally unique event key (for example
`UNIQUE(grievance_id, channel, event_key)`) and `INSERT OR IGNORE` / upsert semantics;
return the existing row on retry; document the key contract.

---

## B8 — `requires_human_review` fails open on missing confidence — MEDIUM (latent)

**Where:** `backend/app/policy.py:62-71`.

```python
if category_confidence is not None and category_confidence < MIN_CONFIDENCE:
    return Decision(False, 'LOW_CONFIDENCE', ...)
return Decision(True, 'ROUTING_PERMITTED', ...)
```

`None` (or an out-of-range value) routes as permitted. `evaluate_auto_close`
(`policy.py:49`) correctly fails closed on `None` / out-of-range. Today
`main.py:185` hardcodes `1.0` for citizen-selected categories, so this is latent;
it becomes reachable if optional confidence is persisted.

**Fix:** fail closed when confidence is `None` or outside `[0, 1]`, matching
`evaluate_auto_close`.

---

## B9 — Dispute state machine has no working clearance and overwrites notes — MEDIUM

**Where:** `backend/app/main.py:244-274` (direct feedback), `:241` (note update),
`:493-533` (broken clearance).

A disputed case is denied closure and forced to `HUMAN_REVIEW` (`:271-272`). The only
clearance producer is `clear_dispute`, which always 500s (B1). There is no disputes
table; `citizen_feedback` is overwritten on each submission rather than appended.
Result: a disputed case can remain permanently in `HUMAN_REVIEW`.

**Observed:** the dispute note does persist (`scripts/scenario_g_dispute.py` prints
`note 'Still leaking after repair.'`), but clearance returns 500 twice and the only
closure observed was the unauthorized agent bypass in B3.

**Fix:** define the authoritative state machine (`DISPUTE` → `CLEAR_DISPUTE` →
`HUMAN_REVIEW`/`ASSIGNED`), implement clearance transactionally, and keep dispute
notes append-only (or an explicit history table).

---

## Verification status

- `backend/tests`: 158 passed on 2026-12-02 with Python 3.11
  (`C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe -m pytest backend/tests -q`).
- `scripts/sprint_acceptance.py`: observed work-order persistence, 3-day SLA, incident
  grouping, feedback `REOPENED`, `clear_dispute` 500, duplicate outbox rows.
- `scripts/scenario_b_sensitive.py`: protected case `C010` stays `HUMAN_REVIEW`, no work
  order, no auto-close, excluded from incident candidates, but its ID leaks in
  `sla_alerts`.
- `scripts/scenario_g_dispute.py`: dispute note persists; direct closure is denied;
  agent closure bypass closes the case; `clear_dispute` 500.
- These backend issues are **not fixed** by the integration branch. They are recorded
  for the backend owner with reproduction evidence.
