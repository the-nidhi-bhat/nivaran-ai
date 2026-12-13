# NIVARAN Canonical Execution Tracker

Reconciled 13 December 2026 against the [official capabilities](V4_MASTER_ACCEPTANCE_MATRIX.md)
and the verified candidate. PASS is limited to the stated evidence and scope.
Earlier revision references are historical evidence. The independent evaluator
materials were not consulted. See the [local guide](FOUR_ROLE_DEMO.md).

7 BLOCKED · 13 IN_PROGRESS · 2 NOT STARTED · 30 PASS


| ID | Checkpoint | Status | Implementation commit | Acceptance evidence | Dependencies | Limitation |
|---|---|---|---|---|---|---|
| A1 | Preserve baseline and stash | PASS | df3c894 | SHA verified, stash preserved | Git | None |
| A2 | Dedicated development branch | PASS | 6854edb | codex/portal-acceptance based on verified candidate, main merged at eed068c | Git | No main push |
| A3 | Backend fixture stabilization | PASS | 0dcc61e | scripts/build_ci_geography.py; 25 local lifecycle tests | A1-A2 | Synthetic fixture complete |
| A4 | Protected disclosure precedence | PASS | 0dcc61e | 76-pass privacy/safety suite plus focused reruns | A3 | — |
| A5 | Multilingual protected disclosure | PASS | 0dcc61e | Independently authored EN/HI/MR/mixed fixtures | A4 | No independent holdout |
| A6 | Sufficiency and ambiguity gate | PASS | 0dcc61e | Sparse API confirmation held with no work order | A5 | — |
| A7 | Protected information masking | PASS | 0dcc61e | Protected delegation/security suite 76-pass batch | A4-A6 | Role matrix remains browser-verifiable |
| A8 | Synthetic and full geography compatibility | BLOCKED | 0dcc61e | Synthetic fixture and 25 lifecycle tests pass | A3 | Authorized full asset unavailable locally |
| A9 | Routine filing precision | PASS | 0dcc61e | Routine safety-word case remains ASSIGNED | A6 | — |
| A10 | Backend authentication and lifecycle integration | PASS | 00c31ee | API/database reliability 27 passed; auth/security/delegation suites passed | A3-A9 | Browser role fixtures remain separately verified |
| B1 | Hardware and resource check | PASS | 18f9c46 | RTX 3050 6144 MiB detected; i5-13420H/12 logical CPUs; PyTorch 2.15.0+cpu | Laptop | Active environment remains CPU-only |
| B2 | Cached model benchmarking | BLOCKED | 18f9c46 | Existing 0.5B/1.5B/Qwen/E5/Whisper evidence documented | B1 | Heavy inference resource gate not cleared |
| B3 | GPU acceleration investigation | BLOCKED | 18f9c46 | RTX hardware detected; torch.cuda.is_available=false | B1 | Requires separate environment/no package break |
| B4 | Classification accuracy and F1 | IN_PROGRESS | 9186519 | scripts/measure_intake.py, 13/15 development candidates correct, macro F1 0.92 | B2 | Small tuned set. No independent quality claim |
| B5 | Structured extraction | IN_PROGRESS | 8f2f983 | English, Hindi and Marathi bounded quantities and conflicting duration tests | B4 | Explicit phrases only. General extraction quality unmeasured |
| B6 | Contextual clarification | IN_PROGRESS | 8f2f983 | Waste, water and conflicting quantity prompts plus browser clarification | B5 | Open-ended ambiguity still requires citizen review |
| B7 | LangGraph state, checkpoints and resume | PASS | 18f9c46 | Persistent graph and authenticated resume integration tests passed | B5-B6 | — |
| B8 | Tool execution, retry and idempotency | PASS | 3fe6d23 | test_dispatch_retry_and_readback_rollback plus D4 | B7 | Initial work order only |
| B9 | Autonomous routine action and AI audit | IN_PROGRESS | 3fe6d23 | Confirmation-only graph validates, dispatches, verifies and records AI_SYSTEM | B8 | Autonomous dispatch works. No autonomous repair or completion assertion |
| B10 | Trust Trail and frontend AI evidence | PASS | 3fe6d23 | Auditor certificate and officer Trust Trail browser checks plus AI_SYSTEM API readback | B9 | Structured local evidence only |
| C1 | BM25 retrieval benchmark | PASS | 9186519 | BM25 category hit at 1, 3 and 5 each 12/15 on open development probes | — | Does not measure relevance of individual historical records |
| C2 | E5 retrieval benchmark | BLOCKED | c52e782 | E5 unavailable as authority without 4 GiB resource gate | B2 | Cached model/slow window |
| C3 | Hybrid retrieval benchmark | IN_PROGRESS | c52e782 | Deterministic fallback tests passed | C1-C2 | E5 live comparison pending |
| C4 | Recall@1/3/5 and MRR | BLOCKED | c52e782 | Independent corpus not available | C3 | Holdout unavailable |
| C5 | Protected retrieval exclusion | PASS | c52e782 | Protected retrieval and incident exclusion tests passed | C3 | — |
| C6 | Semantic geographic temporal grouping | IN_PROGRESS | c52e782 | Synthetic incident fixtures run | C3 | Live E5 precision pending |
| C7 | Distinct identities and grouping precision | IN_PROGRESS | c52e782 | Protected identity tests passed | C6 | Independent precision corpus pending |
| C8 | SLA history-informed risk baseline | PASS | 00ece23 | scripts/evaluate_sla_history.py temporal evaluation below | C7 | Category estimate underperformed overall baseline |
| C9 | SLA alert persistence and observability | PASS | c52e782 | SLA persistence, idempotency and readback tests passed | C8 | Public observability remains external |
| C10 | Langfuse local and external integration | BLOCKED | c52e782 | Privacy-safe local trace instrumentation implemented | C9 | Credentials/public project owner action required |
| D1 | 52-checkpoint canonical tracker | PASS | — | This document | — | — |
| D2 | Six-capability requirement traceability | PASS | 0eed2b5 | Six official capabilities mapped below | A-C | See each open gate |
| D3 | Atomicity and rollback tests | PASS | ac13c16 | Readback corruption rolled back confirmation, initial order and action audit | A10 | SQLite only |
| D4 | Concurrent repeat-confirmation tests | PASS | 00ece23 | test_concurrent_confirmation_dispatches_once returned 200 and 409 with one order and audit | D3 | Two simultaneous requests |
| D5 | Session expiry and revocation tests | PASS | 18f9c46 | Account lifecycle suite passed | A10 | — |
| D6 | Browser authentication lifecycle | PASS | 0eed2b5 | phase1 and accessibility specs use UI sign-in, recovery, expiry and revocation | A10 | Chromium |
| D7 | Browser protected routes and navigation | PASS | 0eed2b5 | Citizen, regional and auditor role rejection checks plus officer scoped navigation | D6 | Chromium |
| D8 | Keyboard, accessibility and validation states | IN_PROGRESS | 0eed2b5 | Four axe scans clean, 390px width, multilingual forms and Escape dialog checks | D7 | Full keyboard and assistive technology review incomplete |
| D9 | Offline reconnect and draft ownership | PASS | 0eed2b5 | citizen-phase2.spec.ts disconnect, reconnect, acknowledgement, owner scope and replay | D6-D8 | Synthetic local drafts |
| D10 | Routine citizen-officer-citizen demo | PASS | 0eed2b5 | verified-repair.ts UI submission, evidence download, denial for other user and CLOSED readback | A-B | Synthetic water complaint |
| D11 | Protected multilingual human-review demo | IN_PROGRESS | 0eed2b5 | Delegated protected review in officer check, multilingual disclosure separately tested | A-B | Combined multilingual protected browser journey pending |
| D12 | Duplicate incident and SLA demo | PASS | 0eed2b5 | Officer intelligence and regional coordination exercise incident identity, SLA scan and repeat | C | Semantic discovery quality remains C6-C7 |
| D13 | ProofLock dispute and reopening demo | PASS | 0eed2b5 | Two verified-repair scenarios require REOPENED, distinct corrective order and CLOSED | A10 | Officer and regional clearance paths |
| D14 | Setu and Saathi consent demo | PASS | 0eed2b5 | Setu reconnect and Saathi helper draft with 403 on helper confirmation | D9-D10 | Voice fallback only |
| D15 | Backup and restore verification | PASS | 0eed2b5 | Backup and restore scripts round-tripped provisioned SQLite with matching SHA-256 | A10 | Private evidence directory is separate |
| D16 | Clean-machine startup verification | IN_PROGRESS | 0eed2b5 | Bundled geography, four accounts and production runner exercised locally | A-C | Fresh machine install pending |
| D17 | Batch A checkpoint | IN_PROGRESS | 0dcc61e | 76 passed in focused suite; 1 corrected rerun passed | A1-A10 | Full geography asset blocked |
| D18 | Batch B checkpoint | IN_PROGRESS | 3fe6d23 | Checkpoint resume, graph dispatch and local traces exercised | B1-B10 | B2-B6 and B9 remain open |
| D19 | Batch C checkpoint | IN_PROGRESS | 9186519 | Development retrieval and temporal SLA measurements below | C1-C10 | Independent and semantic benchmarks pending |
| D20 | Independent OpenCode handoff | NOT STARTED | — | — | D17-D19 | Frozen holdout |
| D21 | Release rollback and owner approval | NOT STARTED | — | — | D20 | Owner decision |
| D22 | External synthetic trace publish | BLOCKED | — | — | C10 | Credentials/owner configuration |

## Requirement-to-evidence matrix

| Official capability | Local evidence | Limit |
|---|---|---|
| Conversational intake | B4–B7, citizen-preview.spec.ts, test_intake_service.py | Editable text, assisted filing and voice fallback. No speech accuracy claim |
| Safety and policy | A4–A10, D3–D7, D11, test_api.py | Protected workflow requires delegation. Combined multilingual review still open |
| Vector case memory | C1–C5, test_retrieval.py, scripts/measure_intake.py | Local BM25 works. No live vector quality claim |
| Duplicate grouping | C6–C7, regional-admin.spec.ts and officer-v4/check.cjs | Manual coordination preserves member IDs. Semantic accuracy pending |
| Predictive intelligence | C8–C9, D12, scripts/evaluate_sla_history.py | Deadline rules remain active. Empirical alternative did not improve on baseline |
| Backend tools | B8–B10, D10–D15, lifecycle.spec.ts | Local action graph creates the initial order. Citizen verification and human evidence remain required |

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
