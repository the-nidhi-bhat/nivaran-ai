# NIVARAN AI — Engineering Status

## Current milestone: M3 LangGraph orchestration — COMPLETE (verified)

- **Branch:** `feature/m3-langgraph-orchestration` (stacked on verified M2 head `f5db99f`; M2 not yet merged into `develop`)
- **Status:** COMPLETE — implemented, tested, independently reviewed (all findings fixed), committed, pushed. Draft PR #4 open.
- **Commits:** `f5b88cb` (implementation) → `ce0f0c0` (docs) → `f5c2507` (review fixes). Local/remote SHA `f5c2507f6f8cd343a1d10f620261d90fc398f418`.
- **Draft PR #4:** https://github.com/the-nidhi-bhat/nivaran-ai/pull/4 — base `feature/smart-complaint-assistant` (M2 dependency), head `feature/m3-langgraph-orchestration`. Do NOT merge before PR #3 (M2).
- **Review note:** two independent reviewers were READ-ONLY (no shell) so did NOT execute tests; 8/8 and 43/43 are implementer-reported. Reviewers found and I fixed all critical/major/minor findings.
- **LangGraph:** `langgraph==0.2.0` (+ `langchain-core==0.2.43`, `langgraph-checkpoint==1.0.12`). Free, local, zero-cost.

## M3 — what is implemented and verified

Real `StateGraph` (`backend/App/agents/langgraph_orchestration.py`) with typed `ComplaintState` and 8 real nodes:

1. `intake_node` — calls M2 `IntakeService.build_structured_draft`; recommendation-only draft.
2. `clarification_node` — returns honest clarification questions; never invents details.
3. `citizen_confirmation_node` — hard boundary; requires explicit authenticated event; `interrupt_before=['citizen_confirmation']` pauses graph.
4. `policy_gate_node` — invokes deterministic `app.policy` / Category Master; separate authoritative flags; no duplicated rules.
5. `retrieval_node` — calls M1 `app.retrieval.query.search`; protected records excluded at index build; retrieval never gates policy.
6. `decision_node` — routes eligible / human-review / denied; human review does not block filing.
7. `action_node` — calls Samruddhi's REAL backend via `GrievanceBackendAdapter` (typed); only claims success when persisted state is read back.
8. `audit_node` — privacy-safe trace; auto-close denied at filing time.

### Test evidence (executed)
- `python test_m2_cases.py` → **8/8 PASS** (English pipeline→C003, Hindi water→C003, Marathi exposed wire→C010 protected, Romanized Hindi→C003, English exposed wire→C010 protected, unknown→None, prompt injection→None, explicit C010→C010).
- `python test_m3.py` → **43/43 PASS** (Flows A/B/C; unauthenticated confirmation rejected; no-event never auto-submits; E5-disabled exposed wire still C010+HUMAN_REVIEW; prompt injection; backend refusal; read-back failure → READBACK_FAILED; duplicate confirm refused; offline labelled; empty input).
- `python demo_m3_trace.py` → real traces captured: both flows pause at `['citizen_confirmation']`, resume True, 8 audit nodes each; Flow C halts with no action; `protected_records_excluded_at_index=127`.

### Key safety decisions
- Confirmation: graph `interrupt_before` is a workflow gate; `run_graph` requires an explicit authenticated `confirmation_event` (never fabricated). The REAL authorization boundary is the backend's token-verified `POST /api/grievances/{gid}/confirm`.
- Backend adapter: real `create_app()` endpoints in-process via `TestClient` + ephemeral SQLite DB — NOT a network call to a deployed service, no shared persistent state. Success requires a verified read-back; `corr:` key is a correlation label only (backend has no idempotency field).
- Protected meaning is *enforced* in `policy_gate_node` via `effective_category_id` (also when E5 unavailable); routing uses deterministic `policy_confidence`, not raw E5 cosine.
- E5 cosine is NOT calibrated: protected-meaning detection uses deterministic lexical evidence only; E5 ranks categories, never authorizes policy.
- Margin/confidence abstention (MIN_CONFIDENCE=0.85, MIN_MARGIN=0.02) with lexical tie-breaker; generic tokens filtered.
- Sensitive/identity-protected cases remain submittable and route to mandatory human review; never auto-closed/rejected.
- No raw PII, tokens, private text or chain-of-thought in audit traces.

## M2 — verified (earlier)
- E5 environment: sentence-transformers 6.3.0 (global Python 3.11.9); `_e5_available()` True; model `intfloat/multilingual-e5-small`.
- Protected-category fix: exposed wire → C010 (was C020); citizen can still confirm/submit.
- Code: `backend/App/intake/classifier.py` (Nidhi-owned), `backend/App/intake/service.py`.

## Backend contract gap (for Samruddhi — do not edit teammate files)
- `POST /api/grievances` (`NewComplaint`) has no `category_confidence` / `category_source` fields; backend stores `category_confidence=1.0`, `category_source='CITIZEN_SELECTED'`. Graph's calibrated M2 confidence is therefore advisory; backend policy gate is authoritative. Safety (sensitive→human review) holds in both. Request: add optional fields to `NewComplaint` for exact parity.

## Known limitations
- Devanagari (Hindi/Marathi) classification relies on Romanized tokens + E5; pure-Devanagari exposed-wire handled via lexical 'exposed' token; broader Devanagari coverage needs Indic category descriptions.
- Multilingual-e5-small cosine is uncalibrated; abstention is deterministic, not a calibrated probability.

## Next actions
1. ~~Update DECISIONS.md / HANDOFF.md with M3 decisions and backend contract gap.~~ DONE.
2. ~~Independent reviewer + security-reviewer findings.~~ DONE (all findings fixed in f5c2507).
3. ~~Commit, push, Draft PR #4 targeting M2 dependency branch.~~ DONE.
4. Continue to next feasible milestone (M8 multilingual voice input — HackFusion requirement; M4 backend adapters partially realized by the typed adapter) without editing teammate-owned files.
