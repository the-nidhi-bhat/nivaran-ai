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