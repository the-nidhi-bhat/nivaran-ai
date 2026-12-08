# Sprint 01 integration plan

Date: 2026-12-02
Branch: `integration/ai-backend-final` (baseline `fec08b0`, 26 commits ahead of `origin/develop`)
Owners: Nidhi (AI modules), Samruddhi (backend routes/policy/DB), Arati (frontend), Shreya (i18n/a11y)

## Goal

Integrate and verify M1–M8 against the real FastAPI backend without rewriting the
approved architecture, then hand off a truthful status with reproducible evidence.

## Milestones and dependencies

| # | Milestone | Depends on | Status |
|---|---|---|---|
| 1 | Repo truth, ancestry, PR/CI baseline | — | Complete (2026-12-02) |
| 2 | FRS + acceptance criteria (`FRS.md`) | 1 | Complete |
| 3 | Real backend persistence adapter + confirmation boundary | 2 | Complete (tests pass) |
| 4 | AI contract fixes: retrieval results, redaction, trace, resume honesty, read-back | 3 | In verification |
| 5 | Scenario A normal flow | 3 | Pass |
| 6 | Scenario B sensitive/protected policy | 3 | Policy pass; human-review approval **Blocked** (backend) |
| 7 | Scenario C E5 vs lexical retrieval | 3 | Pass (honest labels, real IDs/scores) |
| 8 | Scenario D agent tool → DB → audit | 3 | In verification |
| 9 | Scenario E incident grouping | 3 | Pass (separate IDs preserved); notification dedupe **Fail** |
| 10 | Scenario F SLA deadline/alerts | 3 | Deadline pass; outbox dedupe **Fail** |
| 11 | Scenario G citizen dispute | 3 | Reopen/note pass; clearance **Fail**; agent bypass **Fail** |
| 12 | Scenario H voice transcription | 3 | English real ASR pass; hi/mr **Unverified** |
| 13 | Observability/privacy trace | 4 | Local sanitized export pass; public link **Not created** |
| 14 | Docs/handoff + final test record | 5–13 | In progress |

## Work sequence

1. Freeze baseline and preserve uncommitted sprint fixes (no reset/stash).
2. Fix AI-owned contract gaps (service retrieval/redaction, trace allowlist,
   honest `resumed`, adapter read-back, review-hold submission) with regression tests.
3. Run the full backend suite and standalone AI suites with the authoritative
   Python 3.11 interpreter.
4. Run scenario probes A–H against temporary SQLite; capture exact outputs.
5. Record backend-owned defects with minimal reproduction; do not edit backend files.
6. Produce `TEST_RESULTS.md`, `API_CONTRACT_MATRIX.md`, `OBSERVABILITY.md`,
   `BACKEND_ISSUES_FOR_SAMRUDDHI.md`, and `HANDOFF.md`.
7. Report verified vs blocked vs unverified; no merge, push or branch rewrite.

## Risks and constraints

- The project `.venv` lacks `langgraph`/`faster-whisper`; use system Python 3.11.
- MemorySaver is process memory, not restart-durable; the real authorization boundary
  is the backend token-verified confirm route.
- Protected/sensitive cases must never auto-close; no backend human-review approval
  route exists, so that flow is blocked rather than invented.
- Duplicate notification rows mean retries are unsafe until the backend adds a unique
  event key.
- No paid API, no external account, no public trace URL without explicit authorization.

## Definition of Done

- Every AC in `FRS.md` has a status with evidence (command + observed output).
- All AI-owned fixes have regression tests and the full suite is green.
- Backend blockers are documented with file:line and reproduction, not silently patched.
- Final report separates Completed / Failed / Blocked / Unverified and states what was
  not run.
