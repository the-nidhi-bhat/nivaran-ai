# NIVARAN AI — Delivery Status (Nidhi AI contributions)

Scope: Nidhi-owned AI services only (baseline + M1–M8). Teammate-owned files
(backend `main.py`/`policy.py`/`insights.py`/DB, all frontend) are NOT owned here
and their integration status is reported but not claimed.

Legend: NOT IMPLEMENTED | IMPLEMENTED—UNVERIFIED | MODULE VERIFIED | API INTEGRATED |
PERSISTENCE VERIFIED | END-TO-END VERIFIED | BLOCKED

Verification basis (2026-11-29): `PYTHONPATH=backend python -m pytest backend/tests -q`
→ 78/78 exit 0; six custom suites all exit 0 (test_m2_cases 8, test_m3 43,
test_m8_voice 14, test_m4_adapter 25, test_m5_m6_m7 30, test_integration 31).
GitHub Actions `verify-backend` GREEN on both PR heads.

| Module | Source files | Behavior | Test evidence | Security | API / persistence | Status |
|---|---|---|---|---|---|---|
| M1 retrieval | `backend/app/retrieval/{embed,query,index}.py` | E5 semantic ranking, honest lexical fallback, protected records excluded at index build, redaction | backend pytest retrieval tests; M3/M5 suites | No PII in results; source IDs only | In-process (no HTTP route) | MODULE VERIFIED |
| M2 intake | `backend/app/intake/{classify,classifier,service,extract,abstain}.py` | Category Master-first, C010 natural-language electrical hazard, separate flags, abort/abstain, prompt-injection denylist | test_m2_cases 8/8; pytest 78/78; C010 fix verified | Fail-closed is_protected; no raw cosine as policy confidence | Exposed via `IntakeService.build_structured_draft` | MODULE VERIFIED |
| M3 orchestration | `backend/app/agents/langgraph_orchestration.py` | Typed StateGraph, 8 nodes, conditional routing, confirmation boundary, human-review interrupt | test_m3 43; integration 31 | No forged confirmation; caller-supplied event; effective_category enforcement | Adapter calls real backend routes | MODULE VERIFIED; API INTEGRATED (adapter) |
| M4 adapters | `backend/app/agents/backend_adapter.py` | Real draft/confirm/read-back, officer queue/work-order complete/feedback/audit/insights | test_m4_adapter 25 | Read-back gating; real_call honesty; no leaked creds; admin key via env | Real `create_app()` endpoints, in-process TestClient + ephemeral SQLite | API INTEGRATED; PERSISTENCE VERIFIED (ephemeral, not shared) |
| M5 rootcause | `backend/app/analytics/rootcause.py` | Explainable candidate groups, IDs preserved, no silent merges, protected skipped | test_m5_m6_m7 30; integration 31 | Advisory cosine only; no auto-close | Python service; approval endpoint is Samruddhi dependency | MODULE VERIFIED (API persistence BLOCKED on Samruddhi) |
| M6 SLA | `backend/app/analytics/sla_rescue.py` | Deterministic baseline, pre-breach/overdue, simulated clock, protected restrictions | test_m5_m6_m7 30; integration 31 | Labeled NOT predictive AI; no auto-escalation | Alert persistence is Samruddhi dependency | MODULE VERIFIED (API persistence BLOCKED on Samruddhi) |
| M7 trust trail | `backend/app/observability/{__init__,local,trace}.py`, API instrumentation | Allowlisted local JSONL/JSON events for retrieval, graph, policy, authorization/tools, incidents, SLA, voice, and safe HTTP outcomes | Task 4F focused integration tests; full regression pending | Raw complaint/audio/transcript/credentials/protected identities/private chain-of-thought excluded | Local-only via `NIVARAN_TRACE_DIR`; no public trace route/provider | API INTEGRATED locally; public link remains unconfigured |
| M8 voice | `backend/app/voice/transcribe.py`, `/api/voice/transcribe` | Cache-only faster-whisper loading, consent/size/duration checks, editable transcript, explicit manual fallback | Task 4F focused integration tests; full regression pending | No external speech provider or auto-submission; temp audio removed after request | Existing multipart HTTP route; cached model only | API INTEGRATED locally; WER/CER and language accuracy UNVERIFIED (no genuine labeled recordings) |

## Known blockers (not Nidhi-owned)
- Missing backend endpoints (escalation, outbox, incident approve/reject, persisted
  SLA alerts, trace publishing, optional confidence fields): see `M4_CONTRACT_GAPS.md` (Samruddhi).
- Genuine EN/HI/MR speech recordings with reference transcripts for WER/CER and representative latency measurements are unavailable in the repository.
- Public sanitized trace publishing is not implemented; no observability account or public trace URL is configured.
- Frontend/officer integration: Arati/Shreya branches (not verified here).

Do NOT label any module END-TO-END VERIFIED on the strength of isolated tests alone.
