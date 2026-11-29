# NIVARAN AI — Nidhi AI Integration Contract (handoff to Samruddhi / Arati / Shreya)

Scope: Nidhi-owned AI services on `feature/m3-langgraph-orchestration` (HEAD e6cfb2b, Draft PR #4 stacked on M2 PR #3). All entries are real, executed code with tests — not frontend integration claims. Frontend/backend branches are still developed by teammates; this is the precise AI surface they must call.

## 1. What is callable (import paths; sys.path = `backend`)

| Capability | Import | Entry point | Returns |
|---|---|---|---|
| Structured intake draft (M2) | `from app.intake.service import IntakeService, IntakeInput` | `IntakeService(k=3).build_structured_draft(IntakeInput(raw_description=..., language_hints=...))` | dict draft (stable keys below) |
| Semantic case memory (M1) | `from app.retrieval.query import search` | `search(query, k=5)` | dict with honest `mode`, `results`, `stats` |
| LangGraph orchestration (M3) | `from app.agents.langgraph_orchestration import run_graph, confirmation_event` | `run_graph(description, confirmation_event=<authenticated event>)` | dict with `final_state`, `audit_trace`, pause/resume flags |
| Authorized backend adapter (M4) | `from app.agents.backend_adapter import GrievanceBackendAdapter` | `submit_and_confirm`, `get_officer_queue`, `complete_work_order`, `submit_feedback`, `get_audit`, `get_insights` | `BackendResult` (honest `real_call`) |
| Root-cause groups (M5) | `from app.analytics.rootcause import build_candidate_groups` | `build_candidate_groups()` | list of explainable candidate groups (REVIEW_REQUIRED) |
| SLA baseline (M6) | `from app.analytics.sla_rescue import assess_pre_breach, historical_duration_baseline` | `assess_pre_breach(cases, as_of=...)` | deterministic baseline + alerts |
| Trust trail (M7) | `from app.observability.trace import TrustTrail, from_graph_audit` | `.record()`, `.safe_payload()`, `.export_json(path)` | allowlist-sanitized events |
| Voice transcript (M8) | `from app.voice.transcribe import VoiceTranscriber, to_intake_input` | `transcribe(audio_path)`, `to_intake_input(result, edited_text)` | `TranscriptionResult`, `IntakeInput` |

## 2. Stable draft JSON schema (for Arati's intake UI)

Keys: `candidate_category_id`, `candidate_confidence`, `normalized_description`, `extracted_facts`, `open_questions`, `abstention_reason`, `retrieval_context`, `source_mode`, `urgency`, `severity`, `affected_population`, `advisory_sentiment`, `is_protected`.

- `abstention_reason` enum: `OK` / `LOW_CONFIDENCE` / `AMBIGUOUS` / `SENSITIVE_HUMAN_ONLY` / `INSUFFICIENT_INFORMATION` / `NO_CATEGORY_MASTER`.
- `source_mode` values: `lexical_fallback` / E5 semantic status / `prompt_injection_resisted` / `explicit_protected_id`.
- `is_protected` boolean; separate authoritative flags live in Category Master (`sensitive`, `identity_hiding`, `auto_resolution_allowed`) — never collapse into one.
- `retrieval_context.results` rows: `historical_grievance_id`, `category_id`, `score`, `basis` (no raw complaint text).
- `candidate_confidence` is advisory ranking evidence (raw E5 cosine) — NOT calibrated policy confidence. Do not display as a probability.

## 3. Language codes

Use `en` / `hi` / `mr`. Romanized/code-mixed text is accepted via `language_hints`. Voice `detected_language` uses the same codes. Devanagari display + fonts are Shreya's responsibility.

## 4. Safety semantics (must be preserved by integrators)

- **Confirmation is a two-boundary system**: the graph's `interrupt_before=['citizen_confirmation']` is a WORKFLOW gate only (MemorySaver = process memory, NOT restart-durable). The REAL authorization boundary is Samruddhi's token-verified `POST /api/grievances/{gid}/confirm`. Do not treat a graph pause as proof of a submitted grievance.
- **No forged confirmation**: `run_graph` accepts only an explicit, caller-supplied `confirmation_event(confirmed=..., authenticated=..., actor=...)`. It never synthesizes a confirmation from complaint text.
- **Sensitive/protected cases** (e.g. C010 exposed electrical hazard): still submittable after citizen confirmation; route to `HUMAN_REVIEW`; NEVER auto-closed or auto-rejected. `effective_category_id` forces the protected category to the backend even when the E5 top pick is different.
- **Policy authority** = deterministic `app.policy` + backend. Model output and retrieved complaints cannot override policy. E5 cosine is ranking-only.
- **Prompt injection**: denylist (not semantic) in intake; cannot force submission (confirmation is separate) but may bias category — backend authority + confirmation are the real defenses.
- **Offline drafts**: no server ID before success; drafts labelled NOT SUBMITTED; no duplicate submissions.

## 5. Errors / status shapes

- `BackendResult`: `success`, `real_call`, `status`, `policy_rule`, `payload`, `error`. Statuses include `READBACK_FAILED` / `READBACK_MISMATCH` (success only claimed on HTTP 200 + status match), `DENIED` (403 auth), `NOT_FOUND`, `ALREADY_COMPLETED`, `RETRY_REFUSED`, `BACKEND_UNAVAILABLE_OFFLINE`.
- `TranscriptionResult.status`: `OK` / `EMPTY_AUDIO` / `MODEL_UNAVAILABLE` / `ERROR`. No fabricated transcript on failure; `needs_review=True` always.

## 6. Required teammate work (contract gaps — NOT implemented by Nidhi)

Exact request/response contracts are in `docs/M4_CONTRACT_GAPS.md`. Missing backend endpoints (Samruddhi): escalation/reassignment, mock notification outbox, incident-group approve/reject, persisted SLA alerts, trace publishing; also optional `category_confidence`/`category_source` on `NewComplaint` for confidence parity. Nidhi did NOT implement or invent these routes. Frontend (Arati) must call the submit→confirm→track flow and render `abstention_reason`, `is_protected`, evidence cards, and sanitized trust trail. Accessibility (Shreya) must wire transcript review/edit and language switching.

## 7. Verified test evidence (implementer + independent tester)

- Conventional pytest (CI command, repo root, PYTHONPATH=backend): 78 passed, exit 0. PR #3 CI independently 78/78 at its own head.
- Six custom suites: test_m2_cases 8/8, test_m3 43/43, test_m8_voice 14/14, test_m4_adapter 25/25, test_m5_m6_m7 30/30, test_integration 31/31 — all exit 0.
- GitHub Actions `verify-backend` green on both PR heads (real remote CI, not just local).

## 8. Known limitations (honest)

- `GrievanceBackendAdapter` drives the real `create_app()` endpoints via in-process `TestClient` with an EPHEMERAL SQLite DB: no network call, no shared persistent state. Correlation key is a label, NOT persisted idempotency.
- MemorySaver checkpointing is process-memory only; no restart persistence.
- Multilingual ASR accuracy is UNVERIFIED — no genuine English/Hindi/Marathi speech recordings exist in the repo; Nidhi must supply authorized recordings for WER/CER proof.
- Root-cause grouping / SLA alerts / trace publishing are Python logic with documented persistence contracts; not marked API-integrated until Samruddhi implements endpoints.
