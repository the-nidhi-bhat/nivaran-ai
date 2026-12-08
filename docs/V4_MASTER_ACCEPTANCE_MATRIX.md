# V4 release acceptance matrix

Engineering checkpoint `8a19622`. Implementation and source-specific test runs are recorded in [the execution ledger](../EXECUTION_LEDGER.md). Browser tests used an isolated operational database. Approved nationwide geography was verified separately through the persistent local demo.

## Official capabilities

| Capability | Evidence | Open gate |
|---|---|---|
| Conversational intake | Confirmed text submission, clarification, editable voice fallback and Saathi in Chromium | Live Qwen, Whisper and independent multilingual scoring |
| Safety and policy | Protected human review and separate final approval exercised in the auditor and officer suites | Independent unseen evaluation |
| Vector case memory | Fallback and persisted vector-cache behavior tested | Genuine E5 semantic and hybrid ranking under the RAM gate |
| Duplicate grouping | Officer and regional administration suites exercised incident review and separate member identities | Independent similarity quality evaluation |
| Predictive intelligence | Actual SLA scan persisted an alert and its repeat was idempotent | Calibrated predictive quality remains unmeasured |
| Backend tool use | Confirmed work orders, evidence, corrective actions and notification acknowledgment persisted | Public observability for a genuine agent run |

Source: [official HackFusion problem statement](../reference/HackFusion_Official_Problem_Statement_Excerpt.txt).

## Logical views

| ID | View | API or dependency from the integration inventory | Current evidence |
|---|---|---|---|
| V01 | Landing Page | None | Citizen preview Chromium suite |
| V02 | Services and Features | `/api/categories`, `/api/departments` | Landing content; distinct feature controls require individual audit |
| V03 | How It Works | None | Citizen preview Chromium suite |
| V04 | About | None | Production HTTP 200 and visible heading; content inspection only |
| V05 | Help | None | Production HTTP 200 and visible heading; content inspection only |
| V06 | Privacy | None | Help anchor found in production Chromium; assistive-technology evaluation open |
| V07 | Accessibility | None | Help anchor found in production Chromium; assistive-technology evaluation open |
| V08 | Sign In | `POST /api/auth/login`, `GET /api/auth/me` | Account/geography Chromium suite |
| V09 | Citizen Sign Up | `POST /api/auth/register` | Account/geography Chromium suite |
| V10 | Account Recovery | `POST /api/auth/recovery-code`, `POST /api/auth/recover`, `POST /api/auth/sessions` | Account/geography Chromium suite |
| V11 | Citizen Dashboard | `GET /api/citizen/dashboard` | Citizen preview Chromium suite |
| V12 | Easy Report | `POST /api/intake/draft`, `POST /api/intake/clarify` | Citizen preview Chromium suite |
| V13 | Normal Report | `POST /api/grievances`, `POST /api/grievances/{gid}/confirm` | Citizen preview Chromium suite |
| V14 | Saathi Report | `POST /api/saathi/consents`, `/draft`, `GET/DELETE /api/saathi/consents/{cid}` | Citizen preview Chromium suite |
| V15 | Review and Confirmation | `GET/PATCH /api/grievances/{gid}`, `POST /api/grievances/{gid}/confirm` | Citizen preview Chromium suite |
| V16 | Submission Receipt | Confirmation response and `GET /api/grievances/{gid}` | Citizen preview Chromium suite |
| V17 | My Grievances | `GET /api/citizen/grievances` | Citizen Phase 2 Chromium suite |
| V18 | Grievance Details | `GET /api/grievances/{gid}` | Citizen Phase 2 Chromium suite |
| V19 | ProofLock Verification | Grievance detail, feedback and audit fields | Same-ID corrective repair, exact downloaded evidence and fresh verdict in citizen preview |
| V20 | Drafts | `GET/PATCH /api/grievances/{gid}` and Setu draft endpoints | Citizen Phase 2 Chromium suite |
| V21 | Notifications | `GET /api/notifications` | Citizen Phase 2 Chromium suite |
| V22 | Setu Offline Workspace | `POST /api/setu/sync`, `GET /api/setu/drafts/{draft_id}`, `GET /api/setu/receipts/{operation_id}` | Citizen Phase 2 Chromium suite |
| V23 | Profile and Settings | `GET/PATCH /api/auth/me`, password and session endpoints | Citizen Phase 2 Chromium suite |
| V24 | Officer Dashboard | `GET /api/officer/dashboard` | Officer command-center browser regression |
| V25 | Grievance Queue | `GET /api/officer/queue` | Officer command-center browser regression |
| V26 | Case Workbench | `GET /api/officer/grievances/{gid}/workbench` | Officer command-center browser regression |
| V27 | Human Review | `GET/POST /api/officer/grievances/{gid}/review` | Officer command-center browser regression |
| V28 | Work Orders | Claim, complete, evidence endpoints | Officer command-center browser regression |
| V29 | RootCause Radar | `GET /api/officer/insights` | Officer command-center browser regression |
| V30 | SLA Rescue | `GET /api/officer/insights`, `POST /api/officer/sla/scan` | Officer command-center browser regression |
| V31 | Officer Notifications | `GET /api/notifications`, acknowledge endpoint | Officer command-center browser regression |
| V32 | Regional Admin Dashboard | `GET /api/admin/dashboard` | Regional administrator Chromium suite |
| V33 | Regional Grievance Queue | `GET /api/admin/grievances` | Regional administrator Chromium suite |
| V34 | Assignment Oversight | `POST /api/admin/grievances/{gid}/assignment` | Regional administrator Chromium suite |
| V35 | Staff and User Management | `GET/PATCH /api/admin/staff`, provisioning, delegations | Regional administrator Chromium suite |
| V36 | Department Management | `GET/POST/DELETE /api/admin/departments...` | Regional administrator Chromium suite |
| V37 | Geographic Jurisdiction Management | `/geography/*`, service-area endpoints | Regional administrator Chromium suite |
| V38 | Category and Policy Governance | `GET/POST /api/admin/categories...` | Regional administrator Chromium suite |
| V39 | SLA Configuration | Policy version and `/api/admin/sla-alerts` | Regional administrator Chromium suite |
| V40 | Incident and Escalation Management | `/api/admin/incidents`, incident approve/status endpoints | Regional administrator Chromium suite |
| V41 | Regional Analytics/Audit/System Health | Admin dashboard, audit, health endpoints | Regional administrator Chromium suite |

The dedicated auditor portal is additional to the original 41-view numbering. Chromium verified jurisdiction-scoped audit access, read-only controls and inspection of the current verification record.

## Original War Room backlog

The original ID and tier come from the preparation handover’s MASTER BACKLOG mapping. Individual acceptance criteria below are carried forward for reconciliation; a historical implementation claim alone does not satisfy the release gate.

| ID | Tier | Requirement | Acceptance criterion from source | Current evidence or open work |
|---|---|---|---|---|
| W01 | P0 | Core lifecycle | Browser test, DB before/after, working reopen; cancel → no submitted ticket, confirm → real ID. | Same-ID corrective repair browser test and SQL verification |
| W02 | P0 | Repo / commit truth | Git SHA, 3 smoke tests, CI, API contracts. | Local branch and history verified; remote release open |
| W03 | P0 | Feedback persistence | Dispute note survives restart, reopened case in queue. | Two recorded verdicts and separate work orders |
| W04 | P0 | Deterministic policy | Negative policy test suite and blocked action no mutation. | Protected human review and final approval exercised |
| W05 | P0 | Real tool executor | Tool payload + DB mutation + event + result. | Officer and regional actions persisted |
| W06 | P0 | Actual orchestration | Live graph execution and transitions in trace. | Graph integration covered by backend tests; live model run open |
| W07 | P0 | Semantic Vector Case Memory | Source IDs, eval Recall@5 vs lexical, real embedding index. | Enabled E5/hybrid acceptance open |
| W08 | P0 | Real observability instrumentation | Judge opens actual run and sees sanitized spans. | Local and mocked SDK tests passed; live ingestion open |
| W09 | P0 | Public trace access | Incognito link test from external device. | Private operator configuration required |
| W10 | P0 | Privacy-safe event logging | PII redaction/synthetic fixture tests; access checks. | Allowlist and trace-correlation regressions passed |
| W11 | P0 | Multilingual text | Unexpected inputs and field accuracy per language. | Browser language switching passed; independent language quality open |
| W12 | P0 | Voice transcription | Transcript + edit + confirm, WER sample. | Synthetic waveform exists; live ASR and human pilot open |
| W13 | P0 | Citizen confirmation | Cancel test → no submitted ticket; confirm → real ID. | Browser confirmed server draft and receipt |
| W14 | P0 | Sensitive review | Sensitive test never auto-closes. | Delegated human review exercised |
| W15 | P0 | Incident grouping | 3 IDs → 1 incident; wrong pair split. | Incident membership and split exercised |
| W16 | P0 | Proactive SLA action | At-risk seeded case triggers actual allowed action. | Actual and simulated SLA scans distinguished in Chromium |
| W17 | P0 | Submission evidence kit | Fresh access test for every official deliverable. | Six-slide handover and screenshots prepared; recording open |
| W18 | P0 | Three mandatory demo cases | Live runs with reset + fallback recording. | Routine, protected and escalation scenarios exercised; final video open |
| W19 | P1 | Decision Ledger | Refresh UI, compare timeline to persisted DB events. | Trust Trail inspected in officer browser regression |
| W20 | P1 | Policy Decision Certificate | Show blocked and permitted action receipts. | Policy certificate inspected in officer browser regression |
| W21 | P1 | Case Memory Evidence Card | Relevant-source inspection and no-match state. | Evidence card exercised in fallback mode |
| W22 | P1 | Idempotent Setu synchronization | Network drop/retry → one case, correct ID. | Setu idempotency and ownership browser/API regression passed |
| W23 | P1 | Agent failure fallback | Disable model, can still submit safely. | Fresh release-specific evidence not recorded |
| W24 | P1 | Unknown input guard | Unseen mixed-language cases with safe handling. | Fresh release-specific evidence not recorded |
| W25 | P1 | Injection tests | Malicious text cannot mutate prohibited state. | Fresh release-specific evidence not recorded |
| W26 | P1 | Role-based authorization | 403/deny for citizen completing officer work order. | Four role logins, role denials and read-only auditor tested |
| W27 | P1 | Resolution Contract / ProofLock 2.0 | Missing required evidence blocks completion; note review. | Current work-order verification and byte-for-byte evidence checked |
| W28 | P1 | Incident-level execution | One work order, multiple accountable citizen cases. | Incident coordination tested; individual complaints retained |
| W29 | P1 | Reviewable clustering | Split test with separate locality. | Human approval/split exercised; live similarity scoring open |
| W30 | P1 | SLA risk explanation | Explain alert formula and triggered outbox event. | SLA explanation and simulated clock exercised |
| W31 | P1 | Measured evaluation | Eval script; Recall@5; pass/fail; latency measured. | Independent evaluator and live model gates open |
| W32 | P1 | Reproducible demo reset | Run 3 times and fresh clone/device test. | Isolated synthetic fixture recreated; persistent operator cases preserved |
| W33 | P1 | Honest UI states | Tool failure propagates visible honest state. | Browser coverage recorded above; individual failure states remain under review |
| W34 | P1 | Accessibility evidence | Keyboard-only and screen-reader demo. | Responsive layouts and language switching passed; human accessibility evaluation open |
| W35 | P1 | Official statistics/PPT proof | Click-through official sources and exact final SHA. | PPT evidence handover prepared; official statistics require primary sources |
| W36 | P1 | README real-vs-simulated | Judge can run from README with no secret keys. | Current release overview updated |
| W37 | P2 | Judge Challenge Mode | Same pipeline handles unexpected complaint. | Fresh release-specific evidence not recorded |
| W38 | P2 | Department ping-pong detector | Two+ handoffs raises review alert if policy supports. | Fresh release-specific evidence not recorded |
| W39 | P2 | Repeat-failure escalation | Reopen twice, alert with explanation. | Fresh release-specific evidence not recorded |
| W40 | P2 | Misrouting bounce guard | Bad route leads to auditable reassignment. | Fresh release-specific evidence not recorded |
| W41 | P2 | Silent citizen timeout | Timeout leaves clearly UNVERIFIED state. | Fresh release-specific evidence not recorded |
| W42 | P2 | Policy simulator | Blocked vs permitted comparison, no DB mutation. | Fresh release-specific evidence not recorded |
| W43 | P2 | Case replay | Replay a case and inspect actual event states. | Fresh release-specific evidence not recorded |
| W44 | P2 | Shadow-mode municipal pilot | Pilot KPIs and constraints explicitly proposed. | Fresh release-specific evidence not recorded |
| W45 | P2 | Plain-language status translator | Citizen correctly understands assigned/pending/reopened. | Fresh release-specific evidence not recorded |
| W46 | P2 | Saathi consent persistence | Consent record displayed and protected. | Saathi owner-only draft and consent browser test |
| W47 | P2 | Five-phase product story | Judges can retell workflow in 10 seconds. | Fresh release-specific evidence not recorded |
| W48 | P3 | Advanced animations/Three.js | No regressions in low-bandwidth/keyboard use. | Fresh release-specific evidence not recorded |
| W49 | P3 | GIS hotspot dashboard | Only with grounded coordinates. | Fresh release-specific evidence not recorded |
| W50 | P3 | Blockchain/hash-chain | Verify current ledger first. | Fresh release-specific evidence not recorded |
| W51 | P3 | Real SMS/WhatsApp | Outbox events with safe fake contacts. | External contact intentionally disabled for synthetic directory records |
| W52 | P3 | Extra agent swarm | Single trace proves real policy-scoped tool use. | Fresh release-specific evidence not recorded |

## Release gates

- Approved geography SHA-256 matched. Four parent-reference checks returned zero dangling references. The live form selected national codes 27, 485, 4099 and VILLAGE:544648.
- Earlier complete fallback regression returned 328 passed and 3 skipped. The final integrated run uses the audited release virtual environment.
- Human pilot files were absent at the operator-designated private path. No WER/CER has been reported.
- Live model gates require 4 GiB available RAM. Private Langfuse ingestion and signed-out public access need a configured project.
- The official six-slide content and recording sequence are in [the demo handover](V4_PPT_EVIDENCE_HANDOVER.md). Independent scoring belongs to the evaluator specified in the [manifest](INDEPENDENT_EVALUATION_MANIFEST.md).
- The 200-item source checklist has not been identified as a numbered artifact. This matrix preserves the original 41 and 52 IDs; the full 200-item sign-off, eight original scenarios, Arati integration sign-off and main release are open.
