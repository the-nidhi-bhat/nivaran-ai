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
| A10 | Backend authentication and lifecycle integration | IN_PROGRESS | 0dcc61e | Account, auth, security and protected delegation suite passed | A3-A9 | Broader citizen-officer-citizen rerun pending |
| B1 | Hardware and resource check | PASS | 18f9c46 | RTX 3050 6144 MiB detected; i5-13420H/12 logical CPUs; PyTorch 2.15.0+cpu | Laptop | Active environment remains CPU-only |
| B2 | Cached model benchmarking | BLOCKED | 18f9c46 | Existing 0.5B/1.5B/Qwen/E5/Whisper evidence documented | B1 | Heavy inference resource gate not cleared |
| B3 | GPU acceleration investigation | BLOCKED | 18f9c46 | RTX hardware detected; torch.cuda.is_available=false | B1 | Requires separate environment/no package break |
| B4 | Classification accuracy and F1 | NOT STARTED | — | — | B2 | Independent fixtures |
| B5 | Structured extraction | NOT STARTED | — | — | B4 | — |
| B6 | Contextual clarification | NOT STARTED | — | — | B5 | — |
| B7 | LangGraph state, checkpoints and resume | NOT STARTED | — | — | B5-B6 | — |
| B8 | Tool execution, retry and idempotency | NOT STARTED | — | — | B7 | — |
| B9 | Autonomous routine action and AI audit | NOT STARTED | — | — | B8 | ProofLock remains authoritative |
| B10 | Trust Trail and frontend AI evidence | NOT STARTED | — | — | B9 | — |
| C1 | BM25 retrieval benchmark | PASS | c52e782 | test_retrieval focused suite passed | — | Existing BM25 development threshold |
| C2 | E5 retrieval benchmark | BLOCKED | c52e782 | E5 unavailable as authority without 4 GiB resource gate | B2 | Cached model/slow window |
| C3 | Hybrid retrieval benchmark | IN_PROGRESS | c52e782 | Deterministic fallback tests passed | C1-C2 | E5 live comparison pending |
| C4 | Recall@1/3/5 and MRR | BLOCKED | c52e782 | Independent corpus not available | C3 | Holdout unavailable |
| C5 | Protected retrieval exclusion | PASS | c52e782 | Protected retrieval and incident exclusion tests passed | C3 | — |
| C6 | Semantic geographic temporal grouping | IN_PROGRESS | c52e782 | Synthetic incident fixtures run | C3 | Live E5 precision pending |
| C7 | Distinct identities and grouping precision | IN_PROGRESS | c52e782 | Protected identity tests passed | C6 | Independent precision corpus pending |
| C8 | SLA history-informed risk baseline | PASS | c52e782 | Operational risk SLA test and existing deterministic suite passed | C7 | Not trained/predictive |
| C9 | SLA alert persistence and observability | IN_PROGRESS | c52e782 | Alert readback and idempotency coverage exists | C8 | Public observability remains external |
| C10 | Langfuse local and external integration | BLOCKED | — | Local integration pending | C9 | Owner credentials required externally |
| D1 | 52-checkpoint canonical tracker | PASS | — | This document | — | — |
| D2 | Six-capability requirement traceability | NOT STARTED | — | — | A-C | — |
| D3 | Atomicity and rollback tests | NOT STARTED | — | — | A10 | — |
| D4 | Concurrent repeat-confirmation tests | NOT STARTED | — | — | D3 | — |
| D5 | Session expiry and revocation tests | NOT STARTED | — | — | A10 | — |
| D6 | Browser authentication lifecycle | NOT STARTED | — | — | A10 | — |
| D7 | Browser protected routes and navigation | NOT STARTED | — | — | D6 | — |
| D8 | Keyboard, accessibility and validation states | NOT STARTED | — | — | D7 | — |
| D9 | Offline reconnect and draft ownership | NOT STARTED | — | — | D6-D8 | — |
| D10 | Routine citizen-officer-citizen demo | NOT STARTED | — | — | A-B | — |
| D11 | Protected multilingual human-review demo | NOT STARTED | — | — | A-B | — |
| D12 | Duplicate incident and SLA demo | NOT STARTED | — | — | C | — |
| D13 | ProofLock dispute and reopening demo | NOT STARTED | — | — | A10 | — |
| D14 | Setu and Saathi consent demo | NOT STARTED | — | — | D9-D10 | — |
| D15 | Backup and restore verification | NOT STARTED | — | — | A10 | — |
| D16 | Clean-machine startup verification | NOT STARTED | — | — | A-C | — |
| D17 | Batch A checkpoint | IN_PROGRESS | 0dcc61e | 76 passed in focused suite; 1 corrected rerun passed | A1-A10 | Full geography asset blocked |
| D18 | Batch B checkpoint | NOT STARTED | — | — | B1-B10 | — |
| D19 | Batch C checkpoint | NOT STARTED | — | — | C1-C10 | — |
| D20 | Independent OpenCode handoff | NOT STARTED | — | — | D17-D19 | Frozen holdout |
| D21 | Release rollback and owner approval | NOT STARTED | — | — | D20 | Owner decision |
| D22 | External synthetic trace publish | BLOCKED | — | — | C10 | Credentials/owner configuration |
