# NIVARAN AI — Final AI Engineering Audit (Nidhi-owned modules)

Date: 2026-11-29. Auditor: principal-engineer pass + independent read-only audit subagent.
Branch: `feature/m3-langgraph-orchestration` @ `e6cfb2b` (pre-fix), posted as a follow-up commit.

This document records evidence-based verification of Nidhi's AI contributions (M1–M8).
It is intentionally honest: module/unit verification is NOT full product end-to-end
verification. No teammate-owned file was edited; no test expectation was changed to
hide a defect; no PR was merged.

## A. Git verification
- Repo: `the-nidhi-bhat/nivaran-ai`; remote `https://github.com/the-nidhi-bhat/nivaran-ai.git`.
- Branch: `feature/m3-langgraph-orchestration`; local HEAD `e6cfb2b` matched GitHub remote
  and PR #4 head via `git ls-remote origin` (real remote query, not just local ref).
- PR #3: base `develop`, head `f5db99f`, draft/open, GitHub Actions `verify-backend` SUCCESS.
- PR #4: base `feature/smart-complaint-assistant`, head `e6cfb2b` (updated by this work),
  draft/open, GitHub Actions `verify-backend` SUCCESS.
- `develop` @ `e72e85f` (M1 merge). merge-base develop/M2 = `5b6b764`. Stack is linear and intact.
- Push verified against real remote; no force-push/rebase/merge/reset; no direct push to protected branches.
- Merge performed: NO (both PRs left for human review).

## B. Module verification (M1–M8)
Status legend: MODULE VERIFIED = real code + passing targeted tests; API INTEGRATED =
calls an existing endpoint; PERSISTENCE VERIFIED = real DB state read-back (ephemeral where noted);
BLOCKED = depends on a teammate endpoint/credential/recording not yet available.

| Milestone | Source files | Status | Evidence | Security | External dep / remaining issue |
|---|---|---|---|---|---|
| M1 retrieval | `app/retrieval/{embed,query,index}.py` | MODULE VERIFIED | E5 `intfloat/multilingual-e5-small` cached matrix (673,384), 127 protected excluded, honest mode labels | Protected records excluded at index build; no raw complaint_text in results | Low: `excluded_protected` stat corrected this audit |
| M2 intake | `app/intake/{classifier,classify,service,extract,abstain}.py` | MODULE VERIFIED | 8/8 case tests + 78 pytest; C010 natural-language fix preserved | C010 protected fail-closed; prompt-injection denylist; no raw PII in prompt-injection evidence (fixed) | Runtime path: service uses `classifier.py` when E5 installed, `classify.py resolve_category` fallback |
| M3 orchestration | `app/agents/{langgraph_orchestration,backend_adapter}.py` | MODULE VERIFIED + API INTEGRATED | 43/43; real LangGraph pause/resume; 8 audit nodes | Explicit caller confirmation event only; no forged approval; deterministic policy confidence | MemorySaver is process-memory, NOT restart-durable (documented) |
| M4 adapter | `app/agents/backend_adapter.py` | API INTEGRATED + PERSISTENCE VERIFIED (ephemeral) | 25/25; real read-back of work-order state | Honest real_call; correlation key not idempotency | In-process TestClient + ephemeral SQLite, no shared/persistent backend |
| M5 rootcause | `app/analytics/rootcause.py` | MODULE VERIFIED | 30/30; IDs preserved, no merges | Protected skipped; REVIEW_REQUIRED | API persistence BLOCKED on Samruddhi (`incident-groups/review`) |
| M6 SLA | `app/analytics/sla_rescue.py` | MODULE VERIFIED | 30/30; deterministic baseline | Protected → HUMAN_REVIEW_ONLY, automatic_actions_taken=0 | API persistence BLOCKED on Samruddhi (`sla-alerts`); fixed string-bool parse this audit |
| M7 trust trail | `app/observability/trace.py` | MODULE VERIFIED | 30/30; allowlist sanitization, export_json | No PII/tokens/secrets in traces | Public trace link BLOCKED on credential; local JSON only |
| M8 voice | `app/voice/transcribe.py` | MODULE VERIFIED (interface/fallback) | 14/14 | No fabricated transcript on failure; edit boundary; no external API | ASR accuracy UNVERIFIED — no genuine EN/HI/MR recordings from Nidhi |

Test count ≠ browser integration proof. Frontend (Arati) and localization/accessibility
(Shreya) branches are still in development; no claim of full product E2E is made here.

## C. Correctness fixes (this audit)
| File | Root cause | Fix | Regression |
|---|---|---|---|
| `classifier.py` :203-206 | Prompt-injection result echoed raw complaint (PII) into evidence dict | Replaced with `raw_description_redacted: True` marker | 78 pytest + 6 custom suites |
| `classifier.py` :830 | E5 method label applied whenever category ID was a key, even with None vector (lexical override mislabelled) | Require `e5_vectors.get(final_cat) is not None` | same |
| `retrieval/query.py` :71-74 | `excluded_protected` stat computed eligible count, not excluded count | Sum protected rows directly | same |
| `analytics/sla_rescue.py` :112-113 | `bool('False')` truthy → spurious protected flag from CSV strings | Parse via `any(str(v)=="True" ...)` | same |

FIX #2 (guard `embed.encode` with try/except) was applied then REVERTED: it changed
force-lexical behavior and broke 2 legitimate tests. The sole production caller
(`service.py`) already degrades via a broad except, so direct-caller robustness was
not a real production path. Documented mitigation — no test expectation changed.

## D. Security findings
- Critical: 0. High: 0. No auth bypass, forged confirmation, fabricated success,
  protected auto-close, or raw PII in M1 results / M7 traces.
- Medium (4 fixed this audit): see section C (PII evidence, E5 mislabel, stat, string-bool).
- Medium (documented mitigation, not fixed to avoid behavior/scope change):
  - `_load_protected_categories()` returns all categories and the explicit-protected-ID
    branch accepts any ID; downstream `policy_confidence=0.0` forces human review, so
    this is fail-closed, not an authorization bypass.
  - `abstain.should_abstain()` is dead code (used only by tests); downstream confirmation
    and policy gates still prevent auto-submission.
- Low (documented): over-broad generic fact filter, cosmetic duplicates, raw complaint
  text into local-only E5 (no cloud), `thread_id` un-sanitized in local payload,
  `.gitignore` gaps, hardcoded `C:\Users` paths in test/harness files (not production).
- Tracked-file secret scan: no credential values found (only variable names, UI text,
  test fixtures). `.env` git-history deep scan: UNVERIFIED — blocked by the environment's
  CC Safety Net destructive-command guard; not worked around. Report to human reviewer.
- Dependency audit: langgraph 0.2.0 / langchain-core 0.2.43 compatible; sentence-transformers
  6.3.0; Python 3.11.9 local, CI Python 3.12. No paid services.

## E. Test execution
- `python -m pytest backend/tests -q` (repo root, `PYTHONPATH=backend`, HF offline):
  **78 passed, exit 0** (twice: before and after audit fixes).
- Six custom suites (each separate, HF offline, all exit 0): test_m2_cases 8/8,
  test_m3 43/43, test_m8_voice 14/14, test_m4_adapter 25/25, test_m5_m6_m7 30/30,
  test_integration 31/31 (total 151).
- `python -m py_compile` on edited files: exit 0.
- E5 present: model loads from cache, semantic ranking verified. E5 unavailable:
  `embed.available=False` → honest lexical fallback (`FALLBACK_LEXICAL`).
- Skipped/unverified: online (non-offline) mode, multilingual ASR accuracy (no genuine
  recordings), browser UI, frontend integration, lint/typecheck of teammate frontend.

## F. Integration readiness
- AI output contract documented in `docs/AI_INTEGRATION_HANDOFF.md` (13-key draft schema,
  en/hi/mr language codes, status/error shapes, safety semantics).
- Missing Samruddhi endpoints (exact contracts in `docs/M4_CONTRACT_GAPS.md`): escalation/
  reassignment, notification outbox, incident approve/reject, persisted SLA alerts, trace
  publishing, optional `category_confidence`/`category_source`.
- Aarti: citizen/officer evidence cards consume draft + policy + trace fields (contract only;
  frontend integration pending). Shreya: transcript review + readback + language switching
  (localization branch pending). No merge conflicts detected in the AI branch.
- Merge order: PR #3 (baseline M2) into develop first after human approval; then PR #4
  retargeted to develop (contains subsequent M2 corrections + M3–M8).

## G. Release readiness
AI BRANCH: READY FOR HUMAN MERGE REVIEW — code, tests, security and contracts verified;
two draft PRs green on GitHub; no merges performed.
FULL PRODUCT END-TO-END VERIFIED: NO — requires Samruddhi backend endpoints, Arati frontend,
Shreya localization, genuine speech fixtures, and public trace-link credential.

## H. Human actions remaining (genuinely necessary)
1. Approve and merge PR #3 into develop, then retarget/merge PR #4 (or keep stacked).
2. Samruddhi: implement the endpoints in `docs/M4_CONTRACT_GAPS.md`.
3. Nidhi: provide authorized EN/HI/MR speech recordings for ASR accuracy evaluation;
   decide whether a public sanitized trace link is required (credential).
4. Human/security reviewer: note the unverified `.env` git-history scan (guard-blocked).
