# Planned LangGraph orchestration (not connected)

Graph input: `{description, language, draft_fields, citizen_confirmed, category_candidate, confidence, policy_snapshot, retrieval_ids, requested_actions}`.

Planned nodes: intake -> human confirm interrupt -> policy (pure Python) -> case memory (redacted embeddings) -> candidate incidents -> SLA scoring -> permitted tool action -> audit trace. Tools must be idempotent, role-checked and fail closed. Never let agent text override `policy.py` or claim a webhook succeeded without a persisted result.

The existing FastAPI server is **not** a LangGraph agent; do not imply otherwise until code and traces prove it.
