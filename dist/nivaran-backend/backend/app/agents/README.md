# M3 LangGraph orchestration (connected)

Implemented in `langgraph_orchestration.py` (typed `StateGraph`, `MemorySaver`
checkpoint) with a real backend adapter in `backend_adapter.py`.

Graph input: `{raw_description, language, broad_location, ...}`. Nodes:
intake -> clarification -> citizen confirmation (workflow gate) -> policy gate
-> case memory (redacted) -> decision -> permitted tool action -> audit trace.

**Boundary honesty:**
- The graph's `citizen_confirmation` is a *workflow* gate (`interrupt_before`).
  The **real authorization boundary** is the backend's token-verified
  `POST /api/grievances/{gid}/confirm` in `app.main`. No complaint text can
  force submission or bypass server authorization.
- `backend_adapter.py` drives the **real** `create_app()` endpoints via an
  in-process `TestClient` with an ephemeral SQLite DB. It is NOT a network call
  to a deployed service and has no shared persistent state. The adapter labels
  every result `real_call=True/False` and claims success only after a real
  persisted-state read-back.
- The `corr:` key is a correlation label only; the backend currently has no
  idempotency field (contract gap for the backend owner).

Tools must be role-checked and fail closed. Never let agent text override
`policy.py` or claim an action succeeded without a persisted result. Sensitive /
identity-protected cases route to mandatory human review and are never
auto-closed; uncalibrated E5 cosine is never used as policy confidence.
