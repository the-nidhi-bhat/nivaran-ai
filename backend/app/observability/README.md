# M7 — Trust Trail / observability (implemented, local-first)

Modules: `backend/app/observability/trace.py` and `backend/app/observability/local.py`. Zero-cost, local-first, **no external account required**.

## What is implemented
- `TrustTrail(thread_id)` — `record(node, action, **fields)` appends a **sanitized** event. Only `_SAFE_EVENT_KEYS` (allowlist) survive; values are type-checked, strings capped at 80 chars, nested dicts dropped, lists capped at 20. No raw name/phone/location/complaint text/audio/prompt/chain-of-thought can enter a trace.
- `safe_payload()` → `{trace_id, thread_id, events, sanitized: True, contains_pii: False}` — matches the documented `POST /api/observability/traces` contract.
- `export_json(path)` — writes a sanitized JSON artifact locally (an independently inspectable judge trace). **No network call, no privileged login.**
- static `verify_sanitized(payload)` — rejects out-of-allowlist keys and overlong strings.
- `from_graph_audit(audit_trace, thread_id)` — bridges the M3 graph's in-memory audit_trace into a sanitized TrustTrail.
- `app.observability.local.trace(event, payload)` (also exported as `app.observability.log_trace`) — writes allowlisted JSONL metadata to `NIVARAN_TRACE_DIR/nivaran_trace.jsonl`; it is a no-op when the variable is unset and reports local write failures by error class.
- `trace_context()` assigns a random request-scoped `trace_id` to events emitted during instrumented HTTP operations. It does not link separate requests into one case lifecycle.
- `python scripts/export_sanitized_trace_viewer.py <trace.jsonl> <new-view.html>` creates an offline, read-only view of allowlisted metadata. It refuses to overwrite an existing output; review the export before sharing it.

## What is recorded
agent/node transitions, model/fallback source, category suggestion + effective category, retrieval source IDs, policy decision/reason codes, authorization outcome, actual tool result status + real_call flag, human-review transition, safe error reason, correlation key, auto-close decision.

## Honest limitations / handoffs
- Publishing endpoint `POST /api/observability/traces` is **planned, not implemented** (Samruddhi owns routes — exact contract in `docs/M4_CONTRACT_GAPS.md`). Until then, traces are inspectable locally via `export_json`; no public link is claimed.
- Langfuse/LangSmith are **not connected** — no credential, no external service, no cost. Teammate-owned `/health` flags are left untouched.
- API instrumentation records intake/retrieval, model and workflow outcomes, policy decisions, authorization/tool status, incident/SLA summaries, voice outcomes, and HTTP status/latency. Complaint text, ASR transcript/audio, credentials, protected identities, and private chain-of-thought are not recorded.
- `python test_m5_m6_m7.py` → 30/30 PASS including sanitization (no SECRET-TOKEN, no raw description, str cap, nested dict dropped), verify_sanitized, graph bridge and export. Genuine public-trace-link availability is UNVERIFIED (requires organizer requirement + possible account setup from Nidhi).
