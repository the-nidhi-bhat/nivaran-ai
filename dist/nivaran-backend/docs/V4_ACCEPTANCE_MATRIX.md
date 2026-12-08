# V4 Backend Acceptance Matrix

Status key:

- ✅ COMPLETED AND VERIFIED
- 🟡 IMPLEMENTED BUT NOT FULLY VERIFIED
- 🟠 PARTIALLY COMPLETED
- 🔴 GENUINELY EXTERNALLY BLOCKED
- 🔵 FRONTEND PHASE
- ⚪ INTENTIONALLY DEFERRED OPTIONAL FEATURE

## Consolidated 52-item requirements

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Citizen draft/confirmation | ✅ | `POST /api/grievances`, confirm route |
| 2 | Deterministic category policy | ✅ | Category Master, `app.policy` |
| 3 | Protected cases | ✅ | Sensitive/identity flags and human-review tests |
| 4 | Multilingual intake | 🟠 | EN/HI/MR and mixed controls exist; 50% routine accuracy |
| 5 | M1 Case Memory | 🟡 | E5/BM25, source metadata, protected exclusion |
| 6 | M2 structured extraction | 🟡 | Classification/extraction tests; no calibrated multilingual cert |
| 7 | M3 durable LangGraph | 🟡 | SQLite checkpoints and graph tests; restart/process durability verified in backend |
| 8 | M4 persisted agent execution | ✅ | Work orders, feedback, disputes and corrective routes |
| 9 | M5 RootCause Radar | 🟡 | Candidate grouping; duplicate precision unmeasured |
| 10 | M6 SLA Rescue | ✅ | Deterministic alert and idempotent persisted scan |
| 11 | M7 Trust Trail | 🟡 | Sanitized local traces; public URL unavailable |
| 12 | M8 faster-whisper | 🟡 | Cache-only actual wrapper; human WER/CER unavailable |
| 13 | Citizen dashboard | ✅ | `/api/citizen/dashboard` |
| 14 | Citizen grievance history | ✅ | `/api/citizen/grievances` |
| 15 | Evidence metadata/private evidence | ✅ | Citizen and private evidence routes |
| 16 | ProofLock | ✅ | Completion assertion and citizen confirmation |
| 17 | Partial resolution | ✅ | `PARTIALLY_RESOLVED` corrective lifecycle |
| 18 | Disputes | ✅ | Reopen and open-dispute blocking |
| 19 | Setu sync | ✅ | Exactly-once replay and conflict tests |
| 20 | Lost-acknowledgment recovery | ✅ | Persisted Setu receipts |
| 21 | Saathi consent | ✅ | Grant/revoke/expiry helper draft boundary |
| 22 | Officer queue | ✅ | Scoped, paginated and filtered |
| 23 | Officer workbench | ✅ | Workbench retrieval and policy context |
| 24 | Work-order claim | ✅ | Atomic claim |
| 25 | Completion assertion | ✅ | Persisted work-order completion |
| 26 | Department reassignment | ✅ | Regional-admin scope checks |
| 27 | Misrouting correction | ✅ | Assignment/transfer operations |
| 28 | Incident grouping | ✅ | Human-approved grouping preserving tickets |
| 29 | Incident splitting | ✅ | Authorized split operations |
| 30 | Notification outbox | ✅ | Persisted local notifications |
| 31 | Mock webhook outcome | ✅ | Persisted simulated dispatch audit |
| 32 | Regional dashboard | ✅ | Jurisdiction-filtered dashboard |
| 33 | Regional staff provisioning | ✅ | Regional-admin-only staff routes |
| 34 | Department service areas | ✅ | Validated geographic service areas |
| 35 | Category/policy governance | ✅ | Versioned jurisdiction policy overrides |
| 36 | Regional analytics | ✅ | Scoped regional data routes |
| 37 | Auditor read-only portal | ✅ | Auditor dashboard/audit routes |
| 38 | Trust/certificate read APIs | ✅ | `/api/trust/cases/{gid}` |
| 39 | Policy simulator | ✅ | Shadow policy simulation route |
| 40 | Judge Challenge | 🟡 | Verification/evidence APIs exist; public judge URL missing |
| 41 | Safe replay | 🟡 | Durable graph and audit foundations |
| 42 | Shadow Pilot | ⚪ | Optional future deployment experiment |
| 43 | Emergency guidance | ✅ | EN/HI/MR emergency assessment; no dispatch claim |
| 44 | Account recovery | ✅ | Recovery code and staff authorization |
| 45 | Session revocation | ✅ | Logout/list/revoke/password change |
| 46 | Private evidence | ✅ | Versioned hash/metadata private storage |
| 47 | Data retention controls | 🟠 | Local safeguards exist; full production retention policy remains owner action |
| 48 | Public geographic hierarchy | 🟡 | `/geography/*` uses external read-only V2 asset through `NATIONAL_DB_PATH`; handoff database verified locally outside Git |
| 49 | Geographic authorization | ✅ | Frozen snapshot logic and scoped tests |
| 50 | Backup/restoration | ✅ | Database reliability tests |
| 51 | API contract/OpenAPI | ✅ | 111 operations across 105 paths |
| 52 | Independent handover package | 🟡 | Package and matrix built; V2 asset distributed separately |

## Eight AI modules

M1 Case Memory 🟡, M2 Multilingual Intelligence 🟠, M3 LangGraph 🟡,
M4 Agent Execution ✅, M5 RootCause Radar 🟡, M6 SLA Rescue ✅,
M7 Observability/Trust Trail 🟡, M8 Voice 🟡.

## Twelve acceptance workflows

| Workflow | Status | Evidence |
|---|---|---|
| A Routine grievance | ✅ | 266-test suite and lifecycle tests |
| B Disputed resolution | ✅ | Dispute/reopen/corrective tests |
| C Protected grievance | ✅ | Protected human-review tests |
| D Voice | 🟡 | Consent/fallback/application interface; human recordings absent |
| E Offline sync | ✅ | Setu exactly-once/replay/conflict tests |
| F Saathi | ✅ | Consent and helper draft tests |
| G Incident/SLA | ✅ | Incident and SLA tests |
| H Regional governance | ✅ | Regional admin tests |
| I Auditor oversight | ✅ | Auditor read-only tests |
| J Failure/recovery | ✅ | Restart, duplicate, expired-session and DB tests |
| K Emergency guidance | ✅ | Intake emergency test |
| L Judge acceptance | 🟡 | Synthetic lifecycle ready; public judge URL blocked |

## Genuine external blockers

1. **Public judge URL:** missing authorized zero-cost account/destination.
2. **WER/CER:** missing consented or licensed labeled human EN/HI/MR audio.
3. **Sealed benchmark score:** no authorized ground-truth access.
4. **V2 asset provisioning:** the 408,752,128-byte database is external to Git and the standalone package. The local handoff asset and read-only package route were verified; each deployment operator must provide the asset and configure `NATIONAL_DB_PATH`.
