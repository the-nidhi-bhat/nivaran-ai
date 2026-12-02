# Sprint 01 verification — final integration pass (updated 2026-12-02)

Date: 2026-12-02
Worktree: `C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-integration`
Branch: `integration/ai-backend-final` (HEAD `fec08b04e1bf93a6550acda040626b20dd031c14`)

## Authoritative environment

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$python = "C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe"
```

Python 3.11 has `langgraph`, `sentence-transformers` 6.3.0 and `faster-whisper`.
The project `.venv` does **not** have LangGraph or faster-whisper; earlier commands that
used it were wrong. All results below use the Python 3.11 interpreter.

## Backend pytest

```powershell
& $python -m pytest backend/tests -q -rs
```

Result: **161 passed in 441.93s (0:07:21)** — 158 original + 3 new intake tests added
by the developer (FIX-1 contract changes, redacted classifier, E5-disabled fallback).
All `def test_` functions in `backend/tests/*.py` pass.

## Standalone AI suites (all exit code 0)

| Command | Result |
|---|---|
| `python test_integration.py` | **33 passed, 0 failed** |
| `python test_m2_cases.py` | **8/8 passed** |
| `python test_m3.py` | **56 passed, 0 failed** |
| `python test_m4_adapter.py` | **33 passed, 0 failed** |
| `python test_m5_m6_m7.py` | **57 passed, 0 failed** |
| `python test_m8_voice.py` | **14 passed, 0 failed** (exit code 0; PowerShell showed a native-stderr warning on the first run only) |

`test_m3.py` covers the real StateGraph: normal flow, sensitive/protected flow,
clarification halt, rejected/empty-actor confirmation (`resumed=False`,
`NO_AUTHENTICATED_CONFIRMATION`, no action), non-sensitive auto-resolution-disabled
review submission, prompt injection, real 422 refusal, read-back failure, duplicate
confirmation `RETRY_REFUSED`, offline backend, and missing-E5 fallback.

`test_m8_voice.py` 14/14 includes missing/empty audio handling, safe_dict privacy,
model-unavailable fallback, and citizen review/edit boundary.

## Sprint acceptance probe

```powershell
$env:SPRINT_WAV = Join-Path $env:TEMP "nivaran_voice_sample.wav"
& $python scripts/sprint_acceptance.py
```

Exact output (2026-12-02):

```
Independent adapter reopened assigned work order: NIV-C0DAE7FB0B
SLA days 3 outbox rows on retry 2
Officer group adapter verified denial, persistence and retry.
Clear without dispute 500
Feedback 200 REOPENED
Clear and retry [500, 500]
semantic [('GRV-00353', 0.9155), ('GRV-00602', 0.8862), ('GRV-00359', 0.8862)]
lexical_fallback [('GRV-00353', 0.244), ('GRV-00145', 0.163), ('GRV-00341', 0.163)]
Synthetic spoken English OK True The water supply pipe is leaking in Bukkar. Please repair the pipeline.
Edited intake True
```

Exit code 0. The probe deliberately prints backend failures as diagnostic evidence;
it does not convert them into passes.

## Scenario probes

### B — protected/sensitive case

`python scripts/scenario_b_sensitive.py` (category `C010`, temporary SQLite):

```
B confirm_status 200 HUMAN_REVIEW
B work_order_created False
B in_incident_candidates False in_sla_alerts True
B agent_feedback 200 HUMAN_REVIEW
B direct_feedback 200 HUMAN_REVIEW
B clear_dispute 500
B final_status HUMAN_REVIEW auto_close_events 0
B RESULT protected case preserved; no auto-close; SLA leak observed = True
```

Protected case stays in `HUMAN_REVIEW`, no work order, no auto-close, excluded from
incident candidates. The SLA alert leak is backend issue B6.

### G — citizen dispute

`python scripts/scenario_g_dispute.py` (routine `C003`, temporary SQLite):

```
G confirm 200 ASSIGNED
G work_order_complete 200 AWAITING_CITIZEN
G dispute 200 REOPENED
G direct_closure_during_dispute 200 HUMAN_REVIEW
G agent_closure_during_dispute 200 CLOSED True
G clear_dispute 500
G final_status CLOSED note 'Still leaking after repair.'
audit ['DRAFT_CREATED','POLICY_GATE','ASSIGN_OR_ESCALATE','WORK_COMPLETED','DISPUTE','AUTO_CLOSE_DENIED','AUTO_CLOSE']
```

The note persists and the direct route denies closure, but the agent route bypasses
the dispute gate and closes the case. This is backend issue B3, not an AI-code path.

## Voice (M8)

Real local ASR with `faster-whisper:small`, synthetic English SAPI WAV:

```json
{"detected_language":"en","real_call":true,"source":"faster-whisper:small",
 "status":"OK","avg_logprob":-0.3598,"needs_review":true,"error":null}
```

Transcript: `The water supply pipe is leaking in Bukkar. Please repair the pipeline.`
It misheard "Bhokar" as "Bukkar"; `to_intake_input` accepted the citizen-edited text
and the draft reached the classifier (`C010` in the M8 test). This is why the UI must
keep the editable transcript and must not claim accurate multilingual transcription.

Hindi/Marathi recognition is **UNVERIFIED**: no genuine hi/mr fixture and no installed
hi/mr Windows voice were available. The frontend still records a local preview only;
there is no `/api/voice/transcribe` HTTP route and no browser E2E claim.

## Trace (M7)

Direct check of `TrustTrail`:

```
thread_id: [redacted]
event_keys: ['action','node','outcome','reason','reason_code','seq','trace_id','ts']
contains_pii: False scanned: True
verify_clean: True
verify_planted: False
```

A token-like `thread_id` is redacted, a planted `raw_description` is dropped,
structured policy reasons survive, and a planted top-level raw key fails
`verify_sanitized()`. No public trace endpoint or link exists; see
`OBSERVABILITY.md`.

## Evaluation artifact warning

`evals/evaluation_report.json` reports `category_accuracy: 13.3` from 2026-11-28 with
all cases in `lexical_fallback`. It predates the current lexical-evidence rescue and
the final M2 suite (8/8) and must **not** be quoted as current accuracy. No fresh
labelled evaluation was run in this pass; category accuracy remains **UNVERIFIED**.
