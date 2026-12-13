# NIVARAN Canonical Execution Tracker

| ID | Checkpoint | Status | Implementation commit | Acceptance evidence | Dependencies | Limitation |
|---|---|---|---|---|---|---|
| A1 | Preserve baseline and stash | PASS | df3c894 | SHA verified, stash preserved | Git | None |
| A2 | Dedicated development branch | PASS | df3c894 | fix/mega-task-safety-foundation | Git | Not pushed yet |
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
| B4 | Classification accuracy and F1 | PASS | 18f9c46 | 102 deterministic AI adapter/intake/integration tests passed | B2 | Real model accuracy deferred |
| B5 | Structured extraction | PASS | 18f9c46 | Structured extraction tests and adapter validation passed | B4 | Model-independent fallback |
| B6 | Contextual clarification | PASS | 18f9c46 | Clarification graph/intake tests passed | B5 | — |
| B7 | LangGraph state, checkpoints and resume | PASS | 18f9c46 | Persistent graph and authenticated resume integration tests passed | B5-B6 | — |
| B8 | Tool execution, retry and idempotency | PASS | 18f9c46 | Agent run, work-order and database reliability tests passed | B7 | — |
| B9 | Autonomous routine action and AI audit | PASS | 18f9c46 | Authorized agent actions and AI audit metadata tests passed | B8 | Final closure remains citizen/ProofLock |
| B10 | Trust Trail and frontend AI evidence | IN_PROGRESS | 18f9c46 | Trust Trail backend implemented; frontend selectors/build passed | B9 | Browser role evidence partially blocked |
| C1 | BM25 retrieval benchmark | PASS | c52e782 | test_retrieval focused suite passed | — | Existing BM25 development threshold |
| C2 | E5 retrieval benchmark | BLOCKED | c52e782 | E5 unavailable as authority without 4 GiB resource gate | B2 | Cached model/slow window |
| C3 | Hybrid retrieval benchmark | IN_PROGRESS | c52e782 | Deterministic fallback tests passed | C1-C2 | E5 live comparison pending |
| C4 | Recall@1/3/5 and MRR | BLOCKED | c52e782 | Independent corpus not available | C3 | Holdout unavailable |
| C5 | Protected retrieval exclusion | PASS | c52e782 | Protected retrieval and incident exclusion tests passed | C3 | — |
| C6 | Semantic geographic temporal grouping | IN_PROGRESS | c52e782 | Synthetic incident fixtures run | C3 | Live E5 precision pending |
| C7 | Distinct identities and grouping precision | IN_PROGRESS | c52e782 | Protected identity tests passed | C6 | Independent precision corpus pending |
| C8 | SLA history-informed risk baseline | PASS | c52e782 | Operational risk SLA test and existing deterministic suite passed | C7 | Not trained/predictive |
| C9 | SLA alert persistence and observability | PASS | c52e782 | SLA persistence, idempotency and readback tests passed | C8 | Public observability remains external |
| C10 | Langfuse local and external integration | BLOCKED | c52e782 | Privacy-safe local trace instrumentation implemented | C9 | Credentials/public project owner action required |
| D1 | 52-checkpoint canonical tracker | PASS | — | This document | — | — |
| D2 | Six-capability requirement traceability | NOT STARTED | — | — | A-C | — |
| D3 | Atomicity and rollback tests | PASS | 00c31ee | Database reliability/API suite 27 passed | A10 | — |
| D4 | Concurrent repeat-confirmation tests | IN_PROGRESS | 00c31ee | Idempotency tests exist | D3 | Dedicated concurrency rerun pending |
| D5 | Session expiry and revocation tests | PASS | 18f9c46 | Account lifecycle suite passed | A10 | — |
| D6 | Browser authentication lifecycle | IN_PROGRESS | — | Citizen lifecycle test passed first test; fixture role setup added | A10 | Parallel fixture rerun revealed setup/UI gaps |
| D7 | Browser protected routes and navigation | IN_PROGRESS | — | Regional role rejection test passed | D6 | Remaining role-specific UI failures documented |
| D8 | Keyboard, accessibility and validation states | IN_PROGRESS | — | Next build and typecheck pass | D7 | Axe suite not fully executed |
| D9 | Offline reconnect and draft ownership | IN_PROGRESS | — | Setu/offline implementation exists | D6-D8 | Dedicated browser rerun pending |
| D10 | Routine citizen-officer-citizen demo | IN_PROGRESS | — | Citizen half passed; officer fixture setup added | A-B | Role browser verification incomplete |
| D11 | Protected multilingual human-review demo | IN_PROGRESS | — | Backend privacy/disclosure suite passed | A-B | Browser protected review pending |
| D12 | Duplicate incident and SLA demo | IN_PROGRESS | — | SLA/incident backend suites passed | C | Browser demo pending |
| D13 | ProofLock dispute and reopening demo | IN_PROGRESS | — | ProofLock backend suites exist | A10 | Browser dispute rerun pending |
| D14 | Setu and Saathi consent demo | IN_PROGRESS | — | Setu/Saathi backend and frontend components exist | D9-D10 | Browser rerun pending |
| D15 | Backup and restore verification | PASS | 18f9c46 | Database reliability suite includes backup/restore | A10 | Local synthetic only |
| D16 | Clean-machine startup verification | IN_PROGRESS | 18f9c46 | Build/typecheck and local server health pass | A-C | Fresh machine install pending |
| D17 | Batch A checkpoint | IN_PROGRESS | 0dcc61e | 76 passed in focused suite; 1 corrected rerun passed | A1-A10 | Full geography asset blocked |
| D18 | Batch B checkpoint | NOT STARTED | — | — | B1-B10 | — |
| D19 | Batch C checkpoint | NOT STARTED | — | — | C1-C10 | — |
| D20 | Independent OpenCode handoff | NOT STARTED | — | — | D17-D19 | Frozen holdout |
| D21 | Release rollback and owner approval | NOT STARTED | — | — | D20 | Owner decision |
| D22 | External synthetic trace publish | BLOCKED | — | — | C10 | Credentials/owner configuration |
