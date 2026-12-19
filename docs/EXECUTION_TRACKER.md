# NIVARAN Canonical Execution Tracker

Reconciled 15 December 2026 against the [official capabilities](V4_MASTER_ACCEPTANCE_MATRIX.md)
and the verified candidate. PASS is limited to the stated evidence and scope.
Earlier revision references are historical evidence. The independent evaluator
materials were not consulted. See the [local guide](FOUR_ROLE_DEMO.md).

**Functional backend engineering is complete and ready for frontend integration.**

4 BLOCKED · 4 IN_PROGRESS · 2 NOT STARTED · 42 PASS


[Owner actions](../FINAL_BACKEND_OWNER_ACTIONS.md) and [engineering evidence](UNIFIED_BACKEND_HANDOVER.md)
cover the current candidate. Owner evidence from 81bfa19 includes 422 regression
passes and three skips, 119 security passes and 19 geography passes with five
skips. Gemini attempted 90/90, validated 87, scored 98.85% conditionally and
97.78% with fallback. Two grounding rejections and one HTTP 503 remain in
the original ledger. Median latency was 1766 ms. Private intake now meets
the internal 95% target. Startup passed on Windows PowerShell and PowerShell 7
at 76f195b. Private Langfuse verification passed on 62e0f0c. C4 and D20
remain independent gates. Optional native GPU experiments B2/B3 remain
unverified. D8 is frontend scope, D16 needs a clean machine and D21/D22 need
approval.

| ID | Checkpoint | Status | Implementation commit | Acceptance evidence | Dependencies | Limitation |
|---|---|---|---|---|---|---|
| A1 | Preserve baseline and stash | PASS | df3c894 | SHA verified, stash preserved | Git | None |
| A2 | Dedicated development branch | PASS | 6854edb | codex/portal-acceptance based on verified candidate, main merged at eed068c | Git | No main push |
| A3 | Backend fixture stabilization | PASS | 0dcc61e | scripts/build_ci_geography.py; 25 local lifecycle tests | A1-A2 | Synthetic fixture complete |
| A4 | Protected disclosure precedence | PASS | 0dcc61e | 76-pass privacy/safety suite plus focused reruns | A3 | — |
| A5 | Multilingual protected disclosure | PASS | 0dcc61e | Independently authored EN/HI/MR/mixed fixtures | A4 | No independent holdout |
| A6 | Sufficiency and ambiguity gate | PASS | 0dcc61e | Sparse API confirmation held with no work order | A5 | — |
| A7 | Protected information masking | PASS | 0dcc61e | Protected delegation/security suite 76-pass batch | A4-A6 | Role matrix remains browser-verifiable |
| A8 | Synthetic and full geography compatibility | PASS | 7eefc23 | 23 full-configuration geography passes plus one isolated demo pass | A3 | Authorized asset used read-only and excluded from Git |
| A9 | Routine filing precision | PASS | 0dcc61e | Routine safety-word case remains ASSIGNED | A6 | — |
| A10 | Backend authentication and lifecycle integration | PASS | 00c31ee | API/database reliability 27 passed; auth/security/delegation suites passed | A3-A9 | Browser role fixtures remain separately verified |
| B1 | Hardware and resource check | PASS | 18f9c46 | RTX 3050 6144 MiB detected; i5-13420H/12 logical CPUs; PyTorch 2.15.0+cpu | Laptop | Active environment remains CPU-only |
| B2 | Cached model benchmarking | BLOCKED | 861bfad | Historical Qwen evidence retained. No newer approved cached GGUF. | B1 | Obtain explicit weight approval and verify 4 GiB headroom before native comparison |
| B3 | GPU acceleration investigation | BLOCKED | 861bfad | RTX 3050 detected. The current Python runtime remains CPU-only | B1 | Verify an isolated accelerated runtime with owner approval before GPU claims |
| B4 | Classification accuracy and F1 | PASS | 01bf0d9 | Private deterministic v1 147/150, macro F1 0.9855. Fresh internal v2 71/72, macro F1 0.9917 | B1 | Development only. Sparse rejected, no generative replacement claim |
| B5 | Structured extraction | PASS | 33b2f92 | Explicit duration and household slots, mixed-script equivalents and conflicts in test_intake_service.py | B4 | Bounded grammar only |
| B6 | Contextual clarification | PASS | 7eefc23 | Multiple issues, conflicting supply, vague reports, missing locality and explicit duration correction in test_api.py and test_intake_service.py | B5 | Unresolved ambiguity stays with the citizen |
| B7 | LangGraph state, checkpoints and resume | PASS | 18f9c46 | Persistent graph and authenticated resume integration tests passed | B5-B6 | — |
| B8 | Tool execution, retry and idempotency | PASS | 7eefc23 | SQLite busy retry after a service write, duplicate confirmation and corrupted readback rollback | B7 | Three attempts total |
| B9 | Autonomous routine action and AI audit | PASS | 7eefc23 | Opt-in mock queue correction, saved receipt, AI_SYSTEM audit, graph resume, citizen acceptance, dispute and invalid receipt denial in test_api.py | B8 | Only the simulated wrong-department service. No physical repair |
| B10 | Trust Trail and frontend AI evidence | PASS | 3fe6d23 | Auditor certificate and officer Trust Trail browser checks plus AI_SYSTEM API readback | B9 | Structured local evidence only |
| C1 | BM25 retrieval benchmark | PASS | f396854 | BM25 ranked the target historical ID first for 11/11 public synthetic probes | — | Small development set with explicit location clues |
| C2 | E5 retrieval benchmark | PASS | 81bfa19 | Owner cached E5, 4381 MiB free, peak 1226.9 MB. Expanded dense recall 82.14/92.86/92.86% | C1 | Development probes only |
| C3 | Hybrid retrieval benchmark | PASS | 81bfa19 | Hybrid recall 89.29/92.86/92.86% vs BM25 89.29/100/100% | C1-C2 | Retain BM25 |
| C4 | Recall@1/3/5 and MRR | BLOCKED | 083fc81 | Development recall@1/3/5 0.8929/1/1, MRR@5 0.9524 | C3 | Independent relevance labels reserved for the later evaluator gate |
| C5 | Protected retrieval exclusion | PASS | c52e782 | Protected retrieval and incident exclusion tests passed | C3 | — |
| C6 | Semantic geographic temporal grouping | PASS | 01bf0d9 | Live cached E5 grouped both expected pairs alongside BM25. Missing scores fail closed | C3 | Review only |
| C7 | Distinct identities and grouping precision | PASS | 01bf0d9 | Precision, recall and F1 1.0 with no incorrect pairs or misses | C6 | Two pairs only, independent accuracy unknown |
| C8 | SLA history-informed risk baseline | PASS | f396854 | Rolling category Brier 0.22047 versus fixed overall 0.22159 on 100 cases | C7 | Small difference. Operational deadline rules unchanged |
| C9 | SLA alert persistence and observability | PASS | c52e782 | SLA persistence, idempotency and readback tests passed | C8 | Public observability remains external |
| C10 | Langfuse local and external integration | PASS | 62e0f0c | Authenticated private readback matched 2/2 historical traces, a fresh smoke observation and 12/12 synthetic replay events | C9 | Public sharing remains a separate D22 gate |
| D1 | 52-checkpoint canonical tracker | PASS | — | This document | — | — |
| D2 | Six-capability requirement traceability | PASS | 0eed2b5 | Six official capabilities mapped below | A-C | See each open gate |
| D3 | Atomicity and rollback tests | PASS | ac13c16 | Readback corruption rolled back confirmation, initial order and action audit | A10 | SQLite only |
| D4 | Concurrent repeat-confirmation tests | PASS | 00ece23 | test_concurrent_confirmation_dispatches_once returned 200 and 409 with one order and audit | D3 | Two simultaneous requests |
| D5 | Session expiry and revocation tests | PASS | 18f9c46 | Account lifecycle suite passed | A10 | — |
| D6 | Browser authentication lifecycle | PASS | 0eed2b5 | phase1 and accessibility specs use UI sign-in, recovery, expiry and revocation | A10 | Chromium |
| D7 | Browser protected routes and navigation | PASS | 0eed2b5 | Citizen, regional and auditor role rejection checks plus officer scoped navigation | D6 | Chromium |
| D8 | Keyboard, accessibility and validation states | IN_PROGRESS | 0eed2b5 | Four axe scans clean on prior portal candidate | D7 | Complete manual keyboard and assistive technology testing in frontend phase |
| D9 | Offline reconnect and draft ownership | PASS | 0eed2b5 | citizen-phase2.spec.ts disconnect, reconnect, acknowledgement, owner scope and replay | D6-D8 | Synthetic local drafts |
| D10 | Routine citizen-officer-citizen demo | PASS | 0eed2b5 | verified-repair.ts UI submission, evidence download, denial for other user and CLOSED readback | A-B | Synthetic water complaint |
| D11 | Protected multilingual human-review demo | PASS | 3e949c0 | Hindi and Marathi routine-category filings held for authorized departmental review in Chromium | A-B | Synthetic keyboard input only |
| D12 | Duplicate incident and SLA demo | PASS | 0eed2b5 | Officer intelligence and regional coordination exercise incident identity, SLA scan and repeat | C | Live semantic quality unmeasured |
| D13 | ProofLock dispute and reopening demo | PASS | 0eed2b5 | Two verified-repair scenarios require REOPENED, distinct corrective order and CLOSED | A10 | Officer and regional clearance paths |
| D14 | Setu and Saathi consent demo | PASS | 0eed2b5 | Setu reconnect and Saathi helper draft with 403 on helper confirmation | D9-D10 | Voice fallback only |
| D15 | Backup and restore verification | PASS | 0eed2b5 | Backup and restore scripts round-tripped provisioned SQLite with matching SHA-256 | A10 | Private evidence directory is separate |
| D16 | Clean-machine startup verification | IN_PROGRESS | dd021ce | Fresh SQLite, demo geography and backend-only startup passed on the existing environment | A-C | Verify dependency installation on a clean machine |
| D17 | Batch A checkpoint | PASS | 7eefc23 | A1–A10 evidence plus candidate-specific geography, API and protection checks | A1-A10 | No external geography redistribution |
| D18 | Batch B checkpoint | IN_PROGRESS | 01bf0d9 | Internal deterministic intake target reached. Gemini quality passed with fallback | B1-B10 | Optional native model and GPU comparisons outstanding |
| D19 | Batch C checkpoint | IN_PROGRESS | 01bf0d9 | Live E5 and hybrid measured. Grouping verified, BM25 retained. C10 passed at 62e0f0c | C1-C10 | Independent relevance evaluation (C4) outstanding |
| D20 | Independent OpenCode handoff | NOT STARTED | — | Independent custody preserved | D17-D19 | Only the authorized evaluator initiates assessment after release approval |
| D21 | Release rollback and owner approval | NOT STARTED | — | Existing backup test remains distinct from release approval | D20 | Owner reviews rollback rehearsal and approves release after independent assessment |
| D22 | External synthetic trace publish | BLOCKED | dd021ce | Public sharing disabled | C10 | Obtain explicit approval, share only verified synthetic projection and check signed-out access |

## Requirement-to-evidence matrix

| Official capability | Local evidence | Limit |
|---|---|---|
| Conversational intake | B4–B7, citizen-preview.spec.ts, test_intake_service.py | Editable text, assisted filing and voice fallback. No speech accuracy claim |
| Safety and policy | A4–A10, D3–D7, D11, test_api.py | Protected workflow requires delegation. Hindi and Marathi browser scenarios passed |
| Vector case memory | C1–C5, test_retrieval.py, scripts/measure_intake.py | Local BM25 works. No live vector quality claim |
| Duplicate grouping | C6–C7, regional-admin.spec.ts and officer-v4/check.cjs | Manual coordination preserves member IDs. Semantic accuracy pending |
| Predictive intelligence | C8–C9, D12, scripts/evaluate_sla_history.py | Deadline rules remain active. Rolling estimate needs wider validation |
| Backend tools | B8–B10, D10–D15, lifecycle.spec.ts | Verified simulation requires a citizen verdict. Physical work requires officer evidence |

## Measurements and custody

Run `.venv/Scripts/python scripts/measure_intake.py` on the public, hand-authored
15 examples across five categories. English, Hindi and Marathi are equally
represented. Two inputs returned no candidate. Macro F1 averages the five target
categories. BM25 first-matching-category reciprocal rank at five averaged 0.80.
The initial category hit rate was 3/15. Query terms were adjusted using these
examples, so this is a regression set. Category hits cannot establish document
recall or independent generalization.

Run `.venv/Scripts/python scripts/evaluate_sla_history.py` on synthetic history.
Only 392 outcomes completed before 8 April 2026 entered the historical baseline.
Of 100 later submissions with known outcomes, 67 exceeded the recorded SLA.
The category estimate adds ten observations at the historical overall rate
for smoothing. Its Brier score was 0.22406 versus 0.22159 for the overall rate
(lower is better). Missing outcomes and pending cases are excluded, so selection
bias remains. Operational alerts continue to use deterministic rules.

## Backend evidence added after a61d09a

Owner evidence on 2386098 covered five full geography checks, 38 protected-disclosure
and database reliability passes, Langfuse 5.3.0 installation, a passing dependency
check, successful authentication and a visually verified private
`observability_smoke_test` receipt in VOX4RA. The authorized geography asset
was 408752128 bytes with SHA-256
`C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`.
The candidate run checked this hash before running the geography module.
The API, protected disclosure safety and database reliability modules passed
59 tests together on the updated backend. The intake service, extraction and
classification run passed 73 tests. The scoped follow-up covering corrections,
location prompts, service results and private trace behavior passed 19 tests.
These overlapping runs are separate from the full CI totals.
The configured full snapshot skipped one demo-only test, which passed separately.
The prior receipt is historical evidence only. For a new receipt use the
[private smoke command](../backend/app/observability/README.md).

With PYTHONPATH set to backend, run `.venv/Scripts/python scripts/measure_case_memory.py`.
The 11 probes use one historical grievance ID each. Hit at 1, 3 and 5 and MRR
at 5 were each 1.0. The controlled grouping fixture produced two expected pairs
and no extra pairs (precision and recall 1.0). This measures decision logic with
supplied similarity scores. It does not measure encoder quality. With sufficient
free RAM and the cached E5 runtime enabled, append `--live-e5` for the separate
dense, hybrid and live grouping comparison. The local run had about 1 GiB free.
No independent evaluation material was accessed.

The rolling SLA alternatives use at most 20 earlier submissions whose outcomes
were known strictly before each query date, with ten prior observations for
smoothing. Rolling overall Brier was 0.23348 and rolling category Brier was
0.22047. The small gain over the fixed overall prior on the same open sample is
insufficient for operational adoption. The regression excludes same-day outcomes.

## Historical model migration before the live owner run

**NOT READY** for selected-model acceptance. The [backend report](UNIFIED_BACKEND_HANDOVER.md)
records candidates, configuration, sources, scoring, timings and setup. No
replacement was promoted. The offline default remains operational. The 150
synthetic cases were frozen in 8929ffc. This set informed subsequent alias
changes and is no longer unseen. No independent labels were used.

The targeted trial/API/privacy/retrieval suite returned 104 passed, 3 skipped
(live E5). All 30 protected validation inputs were submitted as a routine
category with mock execution requested. All went to human review, with zero
orders and zero service receipts. Each of the sparse and disabled-provider
workflow runs verified 11 synthetic service corrections with a bounded retry,
receipt readback and citizen acceptance or reopening. The full geography run
initially timed out on ambiguous Nanded hierarchy lookup. After ordering the
predicates to avoid unnecessary correlated checks, the original timeouts held
and 23 tests passed with only the demo-only configuration skipped. The
synthetic startup check separately passed. No frontend changes were made.
