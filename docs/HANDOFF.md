# NIVARAN AI — M2 Handoff

## Samruddhi (Typed intake service invocation, policy handoff, citizen confirmation, audit metadata, error handling and state boundaries)

- **IntakeService.build_structured_draft(IntakeInput)** — produces recommendation-only draft dict
- **Draft → confirm → policy → ProofLock chain** — deterministic, never auto-submits
- **Protected category flow**: complaint meaning → C010 (exposed wire) → SENSITIVE_HUMAN_ONLY abstention → citizen confirms → human review required
- **Policy boundaries**: `app.policy.MIN_CONFIDENCE = 0.85` — fail-closed below threshold
- **Error handling**: `_e5_available()` degrades gracefully to lexical fallback; classifier exceptions → fallthrough to lexical path
- **State boundaries**: `is_protected`, `sensitive`, `identity_hiding`, `auto_resolution_allowed` tracked as distinct flags per Category Master

## Aarthi (Original text, clarifications, editable summary, uncertainty notices, language display and confirmation UI states)

- **Original text preservation**: citizen's raw `raw_description` stored in draft output as `normalized_description`
- **Clarifications**: `open_questions` field in draft for citizen follow-up when information is insufficient
- **Editable summary**: `extracted_facts` — keyword tokens that matched the category (e.g., ['electric', 'wire', 'exposed'])
- **Uncertainty notices**: `abstention_reason` field — `LOW_CONFIDENCE`, `SENSITIVE_HUMAN_ONLY`, or `INSUFFICIENT_INFORMATION`
- **Language display**: raw description displayed as-is; language-dependent tokenization handled by E5 tokenizer
- **Confirmation UI states**: 
  - `source_mode` values: `prompt_injection_resisted`, `explicit_protected_id`, `LEXICAL_FALLBACK`, `E5_SEMANTIC`
  - `is_protected` boolean for UI warning/disabled actions
  - `abstention_reason` displayed to explain why no category was suggested

## Shreya (Localization keys, Marathi/Hindi questions, accessible readback, voice transcript review, Saathi offline-draft distinctions)

- **Localization keys**: category IDs (C003, C004, C010, etc.), abstention reasons (LOW_CONFIDENCE, SENSITIVE_HUMAN_ONLY, INSUFFICIENT_INFORMATION)
- **Marathi/Hindi questions**: 
  - Marathi exposed electric wire → C010 (protected electrical-safety category)
  - Hindi water supply → C003 or C004 depending on leakage vs irregular
  - Romanized Hindi supported via E5 multilingual embeddings
- **Accessible readback**: draft output fields mapped to screen-reader friendly labels
- **Voice transcript review**: Audio → transcript → `IntakeInput(raw_description=transcript)` → draft
- **Saathi offline-draft distinctions**: draft built without network call; policy actions require confirmation gate

## M2 Branch — feature/smart-complaint-assistant

- **Base**: develop
- **Current state**: M2 implementation with semantic classifier integration
- **Pending**: Hindi Devanagari description updates for full Devanagari classification
- **PR**: Draft PR #3 should be updated with verified changes

## M3 LangGraph Handoff (IMPLEMENTED — branch `feature/m3-langgraph-orchestration`)

- **Graph**: `backend/app/agents/langgraph_orchestration.py` — `StateGraph` with typed `ComplaintState`, 8 nodes, `MemorySaver` checkpoint, `interrupt_before=['citizen_confirmation']`.
- **Nodes invoke existing services**: `intake_node` → `IntakeService.build_structured_draft`; `policy_gate_node` → deterministic `app.policy`; `retrieval_node` → `app.retrieval.query.search` (privacy-filtered); `action_node` → typed backend adapter calling Samruddhi's REAL API. No duplicated policy logic, no direct DB writes.
- **Confirmation is a real boundary**: graph pauses before `citizen_confirmation`; resume requires an explicit authenticated event (`confirmation_event(authenticated=True, actor=...)`). Confirmation is never inferred from complaint text. Unauthenticated confirmation is rejected.
- **Human review**: sensitive/protected cases (e.g. C010) are still SUBMITTED (filing is never blocked) but route to `HUMAN_REVIEW` and can never be auto-closed/rejected.
- **Evidence**: `python test_m3.py` → 33/33 pass; `python demo_m3_trace.py` → real traces (pause/resume at confirmation, 8 audit nodes, protected records excluded at index = 127). `python test_m2_cases.py` → 8/8 pass.

### Contract gap for Samruddhi (backend owner — do NOT edit teammate files)

- `POST /api/grievances` (`NewComplaint`) currently accepts only `description`, `category_id`, `broad_location`. It stores `category_source='CITIZEN_SELECTED'`, `category_confidence=1.0` (main.py line ~116).
- Consequence: the M2 classifier's calibrated confidence (e.g. 0.849 for routine complaints) is not transmitted; backend `confirm` uses 1.0, so a non-protected low-confidence case becomes `ASSIGNED` while the graph's local advisory policy gate would request human review.
- Safety holds in BOTH paths (sensitive cases still go to HUMAN_REVIEW because their flags are authoritative), but exact confidence parity requires a backend change.
- **Requested change**: add optional `category_confidence: float | None` and `category_source: str | None` to `NewComplaint`; persist and use them in `confirm` instead of the hardcoded 1.0 / CITIZEN_SELECTED. This is a backward-compatible additive change; existing callers unaffected. No change was made to teammate-owned files.

### Other teams

- **Aarthi**: graph `final_state` exposes `policy_rule`, `human_review_required`, `auto_close_decision`, `action_result` (with real backend `status`) for evidence cards / confirmation UI states.
- **Shreya**: utterance → transcript → `run_graph(transcript)` works; `open_questions` and `abstention_reason` from the draft feed accessibility readback and Easy Mode notices.

## M2 Branch — feature/smart-complaint-assistant

- **Base**: develop
- **Current state**: M2 implementation with semantic classifier integration (verified, stacked under M3)
- **Pending**: Hindi Devanagari description updates for full Devanagari classification
- **PR**: Draft PR #3 should be updated with verified changes (M3 stacked on its head; retarget to develop after M2 merges)