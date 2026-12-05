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
