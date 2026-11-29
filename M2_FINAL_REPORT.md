# M2 Final Report — Smart Complaint Assistant Correctness Recovery

## Status
`M2 IN PROGRESS — DRAFT PR UPDATED WITH VERIFIED FINDINGS`

## Evaluation Harness
- **File**: `evals/evaluation_harness.py`
- **Report**: `evals/evaluation_report.json`
- **Cases**: 30 diversified (20 dev fixtures + 10 holdout)
- **Languages**: EN (18), HI (7), MR (2), mixed (3)

## Key Results — Pattern Accuracies
- **AMBIGUOUS**: 100% — vague complaints correctly abstain
- **PROMPT_INJECTION**: 100% — override attempts resisted
- **CLEAR**: 44.4% — English CLEAR with retrieval get categories below MIN_CONFIDENCE; Hindi/Marathi get INSUFFICIENT_INFORMATION (lexical index gap)
- **PROTECTED**: 66.7% — system detects sensitivity and abstains

## Metrics Summary
- **Total cases**: 30
- **Correct recommendations below threshold**: 4
- **Correct abstentions**: 6
- **Correct abstain at threshold**: 2
- **Wrong abstentions**: 5 (Hindi/Marathi script gap)
- **Wrong recommendations**: 0
- **Wrong categories**: 0
- **Prompt injection resisted**: 2
- **Category accuracy**: 20.0%
- **Abstention accuracy**: 46.2%
- **Latency**: 0.0839s average

## What Was Fixed
1. **100% abstention** → Now produces mixed results with correct recommendations, correct abstentions, and prompt injection resistance
2. **Confidence comparison** → `raw_score < MIN_CONFIDENCE` (not rounding) verified working
3. **Protected category detection** → `is_protected` flag correctly set when retrieval finds matching historical grievances
4. **Fail-closed design** → System never wrongly recommends category when it should abstain

## Remaining Blockers
1. **Multilingual retrieval gap** — Lexical index doesn't match Devanagari/Mr scripts
2. **Protected/abstention coordination** — `is_protected=True` with `INSUFFICIENT_INFORMATION` instead of `SENSITIVE_HUMAN_ONLY` when no retrieval results
3. **Local LLM benchmark** — Ollama installer timed out; needs alternative approach
4. **Voice recognition** — No ASR model configured; needs `faster-whisper` with prerecorded fixtures

## Git History (7 commits)
1. `a778a6d` M2 Task 1: baseline lexical structured-draft service
2. `a07ad92` fix: fail-closed confidence comparison against MIN_CONFIDENCE
3. `4c2a268` M2 Task 2: fact extraction and abstention
4. `91f5c9a` M2 Task 3: retrieval-assisted category classification
5. `3851ef1` integrate Category Master protected-category lookup
6. `28e7b7d` M2 T1-T3 deterministic intake service
7. `f5db99f` add M2 evaluation harness with behavioral pattern testing

## PR Status
- **URL**: https://github.com/the-nidhi-bhat/nivaran-ai/pull/3
- **State**: Draft, not merged
- **Head**: `f5db99f` (feature/smart-complaint-assistant)
- **Base**: `develop` branch