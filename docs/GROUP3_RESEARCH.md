# Group 3 War Room reconciliation

Source: preparation workspace WAR_ROOM_REQUIREMENT_MAPPING.md, master backlog IDs 01–52. Priority is preserved. Status refers to this local branch.

| ID | Priority | Requirement | Status | Evidence or dependency |
|---|---|---|---|---|
| 01 | P0 | Core lifecycle | PARTIAL | Citizen portal workflow; combined four-role website demonstration pending. |
| 02 | P0 | Repo / commit truth | PARTIAL | Exact baseline and innovations OpenAPI compared; combined release pending. |
| 03 | P0 | Feedback persistence | PARTIAL | Dispute records persist; UI readback awaits frontend. |
| 04 | P0 | Deterministic policy | IMPLEMENTED | backend/app/policy.py; backend/tests/test_security.py and test_research_workflows.py. |
| 05 | P0 | Real tool executor | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 06 | P0 | Actual orchestration | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 07 | P0 | Semantic Vector Case Memory | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 08 | P0 | Real observability instrumentation | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 09 | P0 | Public trace access | BLOCKED | External public sharing and independent access verification pending. |
| 10 | P0 | Privacy-safe event logging | PARTIAL | Trust export emits aggregate count; external instrumentation review pending. |
| 11 | P0 | Multilingual text | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 12 | P0 | Voice transcription | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 13 | P0 | Citizen confirmation | IMPLEMENTED | backend/app/main.py confirm_record; backend/tests/test_setu.py and test_citizen_portal.py. |
| 14 | P0 | Sensitive review | IMPLEMENTED | backend/app/authorization.py and policy.py; backend/tests/test_protected_review_delegation.py. |
| 15 | P0 | Incident grouping | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 16 | P0 | Proactive SLA action | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 17 | P0 | Submission evidence kit | PARTIAL | Local tests, HTTP inventory and reconciliation exist; release evidence kit pending. |
| 18 | P0 | Three mandatory demo cases | PARTIAL | Routine/dispute/protected tests; combined multilingual demo pending. |
| 19 | P1 | Decision Ledger | PARTIAL | trust_certificates.py records new decisions; older audit events have no certificates. |
| 20 | P1 | Policy Decision Certificate | PARTIAL | Per-case hashed decisions with policy references; no external anchor. |
| 21 | P1 | Case Memory Evidence Card | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 22 | P1 | Idempotent Setu synchronization | IMPLEMENTED | backend/app/setu.py; backend/tests/test_setu.py concurrent replay and restart. |
| 23 | P1 | Agent failure fallback | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 24 | P1 | Unknown input guard | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 25 | P1 | Injection tests | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 26 | P1 | Role-based authorization | IMPLEMENTED | backend/app/authorization.py; backend/tests/test_authorization.py. |
| 27 | P1 | Resolution Contract / ProofLock 2.0 | PARTIAL | ProofLock deadline and corrective tests; private binary linkage to rule validation pending. |
| 28 | P1 | Incident-level execution | PARTIAL | Individual tickets preserved; operational integration with incident AI pending. |
| 29 | P1 | Reviewable clustering | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 30 | P1 | SLA risk explanation | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 31 | P1 | Measured evaluation | GROUP2_DEPENDENCY | Group 2 owns the AI implementation and joint verification. |
| 32 | P1 | Reproducible demo reset | PARTIAL | New temporary SQLite instance per test; no public reset endpoint. |
| 33 | P1 | Honest UI states | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 34 | P1 | Accessibility evidence | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 35 | P1 | Official statistics/PPT proof | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 36 | P1 | README real-vs-simulated | PARTIAL | Group 3 handoff exists; combined release documentation pending. |
| 37 | P2 | Judge Challenge Mode | PARTIAL | Unscripted synthetic inputs use ordinary APIs; judge interface pending. |
| 38 | P2 | Department ping-pong detector | PARTIAL | Returning to a prior department on the same order is blocked. Threshold alert policy pending. |
| 39 | P2 | Repeat-failure escalation | PARTIAL | Repeat distinct work orders emit escalation; real department response outside demo. |
| 40 | P2 | Misrouting bounce guard | PARTIAL | Assignment preserves case ID; category reclassification is outside this route. |
| 41 | P2 | Silent citizen timeout | IMPLEMENTED | backend/app/prooflock_deadlines.py; backend/tests/test_prooflock_deadlines.py verifies silence and two restarts. |
| 42 | P2 | Policy simulator | IMPLEMENTED | backend/app/research_workflows.py; backend/tests/test_research_workflows.py checks unchanged case state. |
| 43 | P2 | Case replay | PARTIAL | New state transitions replay; historic transitions preceding migration unavailable. |
| 44 | P2 | Shadow-mode municipal pilot | PARTIAL | Read-only case shadow counts; prospective pilot and cohort evaluation pending. |
| 45 | P2 | Plain-language status translator | PARTIAL | Deterministic EN/HI/MR templates; comprehension testing pending. |
| 46 | P2 | Saathi consent persistence | PARTIAL | One routine draft with audit; protected assistance restricted. UI readback pending. |
| 47 | P2 | Five-phase product story | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 48 | P3 | Advanced animations/Three.js | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 49 | P3 | GIS hotspot dashboard | FRONTEND_OWNED | Presentation or interface delivery belongs to the frontend/submission team. |
| 50 | P3 | Blockchain/hash-chain | PARTIAL | Local application hash chain, offline database owner can rewrite it. |
| 51 | P3 | Real SMS/WhatsApp | NOT_APPLICABLE | Real external dispatch excluded by synthetic-data scope. |
| 52 | P3 | Extra agent swarm | NOT_APPLICABLE | Additional swarm excluded by current ownership and scope. |

## Evidence reconciliation — 7 December 2026

This update preserves the original MASTER BACKLOG IDs and P0–P3 tiers above.
It reconciles them against `feature/v4-final-ai` at `29c17b65f7d79bcd229b02dffee6ca3f4dd6f64a`
and the latest recorded tests. “Verified” below means verified at the stated
synthetic/local layer, not production deployment or independent evaluation.
The 41-view list in the separate QA worktree is a coverage checklist, not proof
that 41 production screens passed functional acceptance. No sealed labels were
opened or scored.

| ID | Tier | Current evidence disposition | Remaining acceptance gap |
|---:|:---:|---|---|
| 01 | P0 | PARTIAL — persisted backend lifecycle exists; the current candidate was exercised with its development frontend and API in 34 Playwright tests (5 passed, 23 failed, 6 skipped). | Browser/API/database acceptance is incomplete; the run is not a 41-view pass. |
| 02 | P0 | VERIFIED — exact branch and source commit recorded in the execution ledger. | Final combined candidate and independent cybersecurity review remain outstanding. |
| 03 | P0 | BACKEND-VERIFIED — dispute/reopen persistence is covered by the backend regression checkpoint. | Fresh production-frontend readback is not verified. |
| 04 | P0 | BACKEND-VERIFIED — Category Master and deterministic safeguards remain authoritative; complete backend regression passed before the structured-output change. | Final integrated regression remains outstanding. |
| 05 | P0 | API-INTEGRATED — authorized tool actions use persisted backend routes; the synthetic backend regression passed. | A complete judge-visible live tool trace was not captured. |
| 06 | P0 | API-INTEGRATED — durable LangGraph workflow and explicit citizen-confirmation boundary are implemented. | Fresh end-to-end browser execution on the current candidate remains outstanding. |
| 07 | P0 | PARTIAL — BM25 development controls measured Recall@1 0.917, MRR@5 1.000, 3/3 negative rejections, and 127 protected-record exclusions. | Genuine dense E5 and hybrid comparison are blocked pending a separate eligible inference window. |
| 08 | P0 | PARTIAL — privacy-filtered local trace/export code is present. | Genuine Langfuse ingestion and multi-request public trace access are unverified. |
| 09 | P0 | BLOCKED — no authorized public observability credentials or URL are configured. | Authorized provider/account and signed-out public-access verification. |
| 10 | P0 | BACKEND-VERIFIED — local trace schema is allowlisted and privacy-focused regressions exist. | External trace ingestion and independent privacy review remain outstanding. |
| 11 | P0 | PARTIAL — deterministic synthetic intake agreement was 10/12; the prior genuine Qwen run had 0 validated category IDs in 11 accepted calls. A schema-constrained correction is committed, but has no new genuine-model result. | Re-run the bounded development controls after RAM and exclusive-use gates clear; do not infer semantic accuracy from schema validity. |
| 12 | P0 | IMPLEMENTED, ACCURACY UNVERIFIED — consent-gated local transcription endpoint and fallback exist. | No consented labeled EN/HI/MR reference recordings are available for WER/CER. |
| 13 | P0 | BACKEND-VERIFIED — draft and explicit confirmation remain separate; full backend regression covers the workflow. | Current production UI/API browser confirmation has not been exercised with the backend online. |
| 14 | P0 | BACKEND-VERIFIED — protected cases retain human-review handling and cannot auto-close. | Final integrated browser review remains outstanding. |
| 15 | P0 | PARTIAL — candidate grouping preserves individual cases and excludes protected records. | Live E5 multilingual grouping, locality/time controls, and fresh precision/recall are unmeasured. |
| 16 | P0 | BACKEND-VERIFIED — explainable deterministic SLA scans and persisted alerts are implemented. | No trained prediction claim is made; live external escalation is intentionally absent. |
| 17 | P0 | PARTIAL — repository contracts, test evidence and this reconciliation are available. | A complete submission kit with verified public trace and fresh integrated browser evidence is not ready. |
| 18 | P0 | PARTIAL — routine, protected and dispute paths have backend tests and prior QA-worktree evidence. | A fresh, resettable, single-candidate live demo covering all required scenarios remains outstanding. |
| 19 | P1 | PARTIAL — sanitized Trust Trail/audit records exist. | A single end-to-end ledger/timeline reconciliation across every workflow is not verified. |
| 20 | P1 | PARTIAL — policy certificates and safe trust APIs exist. | Final UI evidence cards and any external trust anchor are not acceptance-verified. |
| 21 | P1 | PARTIAL — workbench/Case Memory API returns retrieval evidence without historical complaint text. | Current production evidence-card interaction and no-match state are not browser-verified. |
| 22 | P1 | BACKEND-VERIFIED — Setu sync receipts and idempotent replay are covered by tests. | Fresh offline/online production-browser acceptance remains outstanding. |
| 23 | P1 | BACKEND-VERIFIED — deterministic fallback and model-unavailable paths are covered by tests. | Current-candidate full browser fallback flow remains outstanding. |
| 24 | P1 | BACKEND-VERIFIED — abstention, missing information and emergency handling have focused regressions. | Broader multilingual field-accuracy labels remain limited to development controls. |
| 25 | P1 | BACKEND-VERIFIED — model-free prompt-injection/security regressions passed. | No result permits model output to authorize tools or override deterministic policy. |
| 26 | P1 | BACKEND-VERIFIED — server-side bearer roles, scope and denial paths are tested. | Production identity assurance and final integrated review remain outstanding. |
| 27 | P1 | BACKEND-VERIFIED — ProofLock preserves officer assertion, citizen verdict, dispute and protected-case constraints. | Assertions are not objective proof of physical repair. |
| 28 | P1 | PARTIAL — incident coordination APIs preserve individual grievance IDs. | A shared incident-level work order with distinct citizen verdicts is not verified. |
| 29 | P1 | PARTIAL — authorized incident approval/split paths exist. | E5 candidate quality and full production UI workflow remain unmeasured. |
| 30 | P1 | BACKEND-VERIFIED — SLA explanations use deterministic reason codes and are not presented as calibrated probabilities. | Field calibration against real outcomes is unavailable and not claimed. |
| 31 | P1 | PARTIAL — BM25 and prior Qwen development results have measured denominators and latency. | Dense/hybrid measurements and independent Phase B scoring remain for the authorized evaluator. |
| 32 | P1 | PARTIAL — tests use isolated synthetic databases. | A safe, operator-facing one-command reset and fresh-device repeatability are not verified. |
| 33 | P1 | PARTIAL — 14 implemented Next.js routes returned HTTP 200; the separate 34-test functional suite reported 5 passed, 23 failed, 6 skipped. | No 41-view functional pass is claimed; investigate timed-out production UI/API workflows. |
| 34 | P1 | PARTIAL — accessible labels/language controls and QA accessibility tests exist. | A current-candidate keyboard/screen-reader/WCAG acceptance pass remains outstanding. |
| 35 | P1 | UNVERIFIED — only synthetic demonstration figures are used in application claims. | Official sources, presentation statistics and final-SHA claim review remain to be independently reconciled. |
| 36 | P1 | PARTIAL — README distinguishes synthetic demonstration and mock actions; its test-count statement is now updated. | A complete submission-ready claim/evidence inventory remains outstanding. |
| 37 | P2 | PARTIAL — ordinary intake can receive unscripted synthetic text. | No privileged-reset-free, judge-facing challenge mode is acceptance-verified. |
| 38 | P2 | PARTIAL — transfer-loop context is represented in backend workflow logic. | Threshold/policy configuration and a fresh supervisor-alert acceptance case remain outstanding. |
| 39 | P2 | PARTIAL — repeated failures can inform escalation logic. | A full repeated-dispute scenario and human-review notification readback are not demonstrated here. |
| 40 | P2 | PARTIAL — authorized assignment/transfer routes preserve the case identity. | A complete bad-route-to-auditable-correction browser scenario remains outstanding. |
| 41 | P2 | BACKEND-VERIFIED — silent citizen timeout remains unverified/pending and is covered by restart tests. | Reminder delivery is local/mock only; silence never authorizes closure. |
| 42 | P2 | BACKEND-VERIFIED — policy simulation is read-only and tests verify case state is unchanged. | No simulation output replaces runtime policy. |
| 43 | P2 | PARTIAL — safe replay APIs cover persisted transitions. | Transitions predating the migration cannot be reconstructed. |
| 44 | P2 | PARTIAL — shadow-mode counts are available for synthetic data. | No municipal partnership or prospective field pilot is claimed. |
| 45 | P2 | PARTIAL — deterministic EN/HI/MR status templates exist. | Citizen comprehension testing is not available. |
| 46 | P2 | BACKEND-VERIFIED — Saathi consent grant/revoke/expiry and helper-draft boundaries are implemented. | Fresh integrated browser readback remains outstanding. |
| 47 | P2 | PARTIAL — the public landing page describes the complaint journey. | A judge retellability test for the five-phase story was not run. |
| 48 | P3 | DEFERRED — advanced animation/Three.js is outside the safe core release. | Reconsider only after accessibility/performance acceptance. |
| 49 | P3 | DEFERRED — no grounded coordinate dataset supports a hotspot map. | Avoid false geographic precision. |
| 50 | P3 | PARTIAL — local integrity/hash-chain mechanisms exist. | A local database owner can rewrite the chain; no external trust anchor is claimed. |
| 51 | P3 | NOT APPLICABLE — external SMS/WhatsApp dispatch is excluded for synthetic records. | Never send mock contacts or webhook IDs externally. |
| 52 | P3 | DEFERRED — a multi-agent swarm is not required for the typed workflow. | Revisit only with evidence of a concrete benefit and authorized review. |

The full backend result remains 308 passed at the 6 December checkpoint; the
7 December structured-output correction separately passed 82 focused tests.
Neither result is represented as a full end-to-end release pass. The candidate
also returned HTTP 200 for all 14 implemented frontend routes in a development
smoke test. The complete candidate browser/API suite did not pass; see
`docs/TEST_REPORT.md`. See `docs/FINAL_AI_EXECUTION.md` for exact commands,
model evidence, runtime gates and external blockers.
