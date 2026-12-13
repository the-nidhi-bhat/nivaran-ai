# NIVARAN Canonical Execution Tracker

| ID | Checkpoint | Status | Implementation commit | Acceptance evidence | Dependencies | Limitation |
|---|---|---|---|---|---|---|
| A1 | Preserve baseline and stash | PASS | df3c894 | SHA verified, stash preserved | Git | None |
| A2 | Dedicated development branch | PASS | df3c894 | fix/mega-task-safety-foundation | Git | Not pushed yet |
| A3 | Backend fixture stabilization | IN_PROGRESS | — | scripts/build_ci_geography.py | A1-A2 | Local snapshot pending |
| A4 | Protected disclosure precedence | IN_PROGRESS | df3c894 | 86 targeted tests baseline | A3 | Final rerun pending |
| A5 | Multilingual protected disclosure | IN_PROGRESS | — | Independent fixtures added | A4 | Model-independent only |
| A6 | Sufficiency and ambiguity gate | IN_PROGRESS | — | Unit fixtures added | A5 | API rerun pending |
| A7 | Protected information masking | NOT STARTED | — | — | A4-A6 | — |
| A8 | Synthetic and full geography compatibility | NOT STARTED | — | — | A3 | Full asset may be blocked |
| A9 | Routine filing precision | NOT STARTED | — | — | A6 | — |
| A10 | Backend authentication and lifecycle integration | NOT STARTED | — | — | A3-A9 | — |
| B1 | Hardware and resource check | NOT STARTED | — | — | Laptop | — |
| B2 | Cached model benchmarking | NOT STARTED | — | — | B1 | CPU-only |
| B3 | GPU acceleration investigation | NOT STARTED | — | — | B1 | Separate environment |
| B4 | Classification accuracy and F1 | NOT STARTED | — | — | B2 | Independent fixtures |
| B5 | Structured extraction | NOT STARTED | — | — | B4 | — |
| B6 | Contextual clarification | NOT STARTED | — | — | B5 | — |
| B7 | LangGraph state, checkpoints and resume | NOT STARTED | — | — | B5-B6 | — |
| B8 | Tool execution, retry and idempotency | NOT STARTED | — | — | B7 | — |
| B9 | Autonomous routine action and AI audit | NOT STARTED | — | — | B8 | ProofLock remains authoritative |
| B10 | Trust Trail and frontend AI evidence | NOT STARTED | — | — | B9 | — |
| C1 | BM25 retrieval benchmark | NOT STARTED | — | — | — | — |
| C2 | E5 retrieval benchmark | NOT STARTED | — | — | B2 | Cached model |
| C3 | Hybrid retrieval benchmark | NOT STARTED | — | — | C1-C2 | — |
| C4 | Recall@1/3/5 and MRR | NOT STARTED | — | — | C3 | Independent corpus |
| C5 | Protected retrieval exclusion | NOT STARTED | — | — | C3 | — |
| C6 | Semantic geographic temporal grouping | NOT STARTED | — | — | C3 | — |
| C7 | Distinct identities and grouping precision | NOT STARTED | — | — | C6 | — |
| C8 | SLA history-informed risk baseline | NOT STARTED | — | — | C7 | — |
| C9 | SLA alert persistence and observability | NOT STARTED | — | — | C8 | — |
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
| D17 | Batch A checkpoint | NOT STARTED | — | — | A1-A10 | — |
| D18 | Batch B checkpoint | NOT STARTED | — | — | B1-B10 | — |
| D19 | Batch C checkpoint | NOT STARTED | — | — | C1-C10 | — |
| D20 | Independent OpenCode handoff | NOT STARTED | — | — | D17-D19 | Frozen holdout |
| D21 | Release rollback and owner approval | NOT STARTED | — | — | D20 | Owner decision |
| D22 | External synthetic trace publish | BLOCKED | — | — | C10 | Credentials/owner configuration |
