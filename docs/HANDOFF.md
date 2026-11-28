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

## Future M3 LangGraph Handoff

- M3 LangGraph nodes will invoke M2 intake service via `IntakeService.build_structured_draft()`
- Policy logic remains in M2 service layer; LangGraph nodes consume the draft output
- No direct database writes from M3; all writes go through the deterministic draft → confirm → policy chain
- Category Master reloads supported via `_load_protected_categories()` and `_load_category_master()`