# M7 — Trust Trail / observability (implemented, local-first)

Modules: `backend/app/observability/trace.py` and `backend/app/observability/local.py`. Zero-cost, local-first, **no external account required**.

## What is implemented
- `TrustTrail(thread_id)` — `record(node, action, **fields)` appends a **sanitized** event. Only `_SAFE_EVENT_KEYS` (allowlist) survive; values are type-checked, strings capped at 80 chars, nested dicts dropped, lists capped at 20. No raw name/phone/location/complaint text/audio/prompt/chain-of-thought can enter a trace.
- `safe_payload()` → `{trace_id, thread_id, events, sanitized: True, contains_pii: False}` — matches the documented `POST /api/observability/traces` contract.
- `export_json(path)` — writes a sanitized JSON artifact locally (an independently inspectable judge trace). **No network call, no privileged login.**
- static `verify_sanitized(payload)` — rejects out-of-allowlist keys and overlong strings.
- `from_graph_audit(audit_trace, thread_id)` — bridges the M3 graph's in-memory audit_trace into a sanitized TrustTrail.
- `app.observability.local.trace(event, payload)` (also exported as `app.observability.log_trace`) — writes allowlisted JSONL metadata to `NIVARAN_TRACE_DIR/nivaran_trace.jsonl`; it is a no-op when the variable is unset and reports local write failures by error class.
- `trace_context()` assigns a random request-scoped `trace_id` to events emitted during instrumented HTTP operations. Confirmation and verdict requests share an opaque case correlation ID.
- `python scripts/export_sanitized_trace_viewer.py <trace.jsonl> <new-view.html>` creates an offline, read-only view of allowlisted metadata. It refuses to overwrite an existing output; review the export before sharing it.

## What is recorded
agent/node transitions, model/fallback source, category suggestion + effective category, retrieval source IDs, policy decision/reason codes, authorization outcome, actual tool result status + real_call flag, human-review transition, safe error reason, correlation key, auto-close decision.

## Honest limitations / handoffs
- Publishing endpoint `POST /api/observability/traces` is **planned, not implemented** (Samruddhi owns routes — exact contract in `docs/M4_CONTRACT_GAPS.md`). Until then, traces are inspectable locally via `export_json`; no public link is claimed.
- Langfuse export is optional. Public ingestion and signed-out viewing remain unverified until the operator configures a project.
- API instrumentation records intake/retrieval, model and workflow outcomes, policy decisions, authorization/tool status, incident/SLA summaries, voice outcomes, and HTTP status/latency. Complaint text, ASR transcript/audio, credentials, protected identities, and private chain-of-thought are not recorded.
- `python test_m5_m6_m7.py` → 30/30 PASS including sanitization (no SECRET-TOKEN, no raw description, str cap, nested dict dropped), verify_sanitized, graph bridge and export. Genuine public-trace-link availability is UNVERIFIED (requires organizer requirement + possible account setup from Nidhi).

## Private operator configuration

Run `scripts/Initialize-PrivateLangfuse.ps1 -ProjectBaseUrl https://YOUR-PROJECT-HOST` in the private PowerShell session that will start the backend. Use the project host shown by Langfuse. The two masked prompts set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY for that session. LANGFUSE_BASE_URL selects the host and LANGFUSE_TRACE_PUBLIC starts at 0. Closing the session discards its environment. An already-running backend needs a controlled restart to inherit new values.

Confirmation, case-memory reads, retry, service verification and citizen verdicts
share an opaque case correlation ID. Pre-filing intake, retrieval and graph steps
share a request ID. The SDK receives only allowlisted event metadata. Public
sharing is disabled even if a legacy environment variable requests it.

In the already configured private PowerShell session, run from the repository root

```powershell
.\.venv\Scripts\python.exe scripts/emit_synthetic_observability_trace.py
```

The smoke command verifies authentication before submitting a synthetic span.
The JSON flags distinguish configuration, authentication, queuing and attempted
flush. Only a separate observations lookup matching both the fresh trace ID and
event name produces INGESTION_VERIFIED (exit 0). A rejected operation gives
FAILED (exit 1). No configuration, an unsupported read API, delayed visibility
or a silent exporter drop cannot establish ingestion (exit 2). An unsuccessful
read does not prove the write failed. The internal trace boolean only indicates
SDK submission without a detected exception. It is never an ingestion receipt.
