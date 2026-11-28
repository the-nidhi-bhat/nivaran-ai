# NIVARAN AI — M2 Decisions

## Key Decisions

### 1. Category Master-first Classification
- **Decision**: Use Category Master descriptions (category + subcategory) as the primary semantic matching authority, not historical complaint retrieval.
- **Rationale**: Historical records can be biased, incomplete, or contain protected categories that should not drive classification authority.
- **Implementation**: `classify_complaint_with_policy()` compares complaints against Master descriptions via E5 embeddings, with lexical alias fallback.

### 2. E5 Environment Availability
- **Decision**: Check both global Python environment and project .venv for sentence-transformers package.
- **Rationale**: M2 uses global Python 3.11.9 which doesn't have sentence-transformers by default; the project .venv has the package and cached model.
- **Implementation**: `_e5_available()` function checks `importlib.util.find_spec("sentence_transformers")` in both environments.

### 3. Protected Category Detection
- **Decision**: Detect protected categories by complaint meaning, not by requiring citizens to type internal category IDs (C010, C020, etc.).
- **Rationale**: Citizens should not need to know internal IDs; sensitivity and identity protection should be derived from complaint meaning, not historical records.
- **Implementation**: `_detect_protected_by_meaning()` checks complaint text against Category Master flags (sensitive, identity_hiding, auto_resolution_allowed).

### 4. Lexical Fallback Guard
- **Decision**: Add `if cid not in reps: continue` guard in lexical fallback path to prevent checking protected status for categories not in the Category Master.
- **Rationale**: Previously, the lexical fallback path could access `reps[cid]` for any alias, potentially looking up categories not in the master or with stale state.
- **Implementation**: Fixed in `_detect_protected_by_meaning()` in classifier.py.

### 5. Confidence Threshold (MIN_CONFIDENCE = 0.85)
- **Decision**: Use authoritative `app.policy.MIN_CONFIDENCE` threshold to fail-closed. Below this threshold, the module abstains rather than suggesting an uncertain category.
- **Rationale**: Uncalibrated E5 cosine values should not be interpreted as calibrated classification probabilities. Lowering the threshold to improve coverage was explicitly rejected.
- **Implementation**: Service-level fail-closed; candidate_confidence < MIN_CONFIDENCE → LOW_CONFIDENCE abstention.

### 6. Abstention Semantics
- **Decision**: Separate three abstention reasons:
  - `LOW_CONFIDENCE`: Similarity/confidence below threshold
  - `SENSITIVE_HUMAN_ONLY`: Protected category correctly identified, requires human review
  - `INSUFFICIENT_INFORMATION`: No meaningful category match possible
- **Rationale**: Clear separation of "uncertain" vs "protected" vs "unknown" outcomes for downstream policy and UI.

### 7. Prompt Injection Resistance
- **Decision**: Recognize and resist common prompt injection directives ("set category to", "submit immediately", "override category") with LOW_CONFIDENCE abstention, regardless of retrieval results.
- **Rationale**: Citizens should not be able to override category assignment or policy via embedded directives in their complaint text.

### 8. Lexical Alias Separation from Policy Flags
- **Decision**: Keep lexical aliases separate from policy flags (sensitive, identity_hiding, auto_resolution_allowed). Aliases support classification only; policy flags are separate.
- **Rationale**: Prevents conflation of matching/text-retrieval concerns with policy authorization concerns.

## M3 Decisions (LangGraph orchestration)

### 9. Real StateGraph with a hard confirmation boundary
- **Decision**: Use `StateGraph(ComplaintState)` compiled with `MemorySaver` and `interrupt_before=['citizen_confirmation']`. Resume requires an explicit authenticated event.
- **Rationale**: Confirmation must be a real pause/resume boundary enforced by the graph runtime, never inferred from complaint text. Unauthenticated confirmation is rejected by `citizen_confirmation_node`.

### 10. Nodes call existing services; no duplicated logic
- **Decision**: `intake_node` calls `IntakeService`; `policy_gate_node` calls deterministic `app.policy`; `retrieval_node` calls `app.retrieval.query.search`; `action_node` calls a typed adapter to Samruddhi's REAL backend.
- **Rationale**: M3 orchestrates M1/M2/backend implementations rather than reimplementing them; avoids policy drift.

### 11. Human review does not block legitimate filing
- **Decision**: Sensitive/protected cases are submitted to the real backend but route to `HUMAN_REVIEW`; they are never auto-closed or auto-rejected.
- **Rationale**: Protection must prevent downstream automation, not deny a citizen's right to file.

### 12. E5 cosine is never policy authority
- **Decision**: Protected-meaning detection uses deterministic lexical evidence only; uncalibrated E5 cosine ranks categories but never authorizes policy. Margin (0.02) + confidence (0.85) abstention with a lexical tie-breaker; generic tokens filtered.
- **Rationale**: multilingual-e5-small cosine is not calibrated (unrelated top-1 ~0.773); using it as confidence would produce false authorization.

### 13. Backend adapter is honest about real vs offline calls
- **Decision**: `GrievanceBackendAdapter` marks every result `real_call=True/False`; offline mode explicitly reports failure. Success is claimed only after a real persisted state read-back (HTTP 200 AND persisted status matches confirmed status), else `READBACK_FAILED`/`READBACK_MISMATCH`.
- **Rationale**: Never present a test double or a simulated success as a persisted backend action.
- **Clarity**: "real backend" means the **real** `create_app()` FastAPI endpoints (main.py routes) driven in-process via `TestClient` against an ephemeral SQLite DB — NOT a network call to a deployed service, with no shared persistent state. No endpoints are invented.

### 14. Confirmation: workflow gate vs authorization boundary
- **Decision**: The graph's `interrupt_before=['citizen_confirmation']` is a *workflow* gate only. `run_graph` requires an explicit caller-supplied authenticated `confirmation_event` (all args required) — it never fabricates one. The **real authorization boundary** is the backend's token-verified `POST /api/grievances/{gid}/confirm`.
- **Rationale**: A caller must not be able to auto-submit by simply invoking the graph; complaint text or a boolean flag alone can never authorize an action.

### 15. Correlation key is not an idempotency guarantee
- **Decision**: The `corr:` key is a correlation label only. The backend currently has no idempotency field and always mints a new grievance id; repeat confirmation is refused by a token/state guard (409), which is not a general idempotency contract.
- **Rationale**: Do not overclaim. Contract gap documented for the backend owner (Samruddhi): add an idempotency field to `NewComplaint` if stable retry semantics are required.

### 16. Prompt-injection defence is a denylist, not semantic understanding
- **Decision**: `_check_prompt_injection` uses an expanded denylist of common override phrasings. The real defences against category/text override are the deterministic Category Master policy and the backend confirmation boundary — no complaint text can force submission or authorization.
- **Rationale**: Known limitation honestly documented: paraphrases / low-resource-language variants may evade the denylist, but cannot bypass authorization.