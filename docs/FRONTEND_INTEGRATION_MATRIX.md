# Frontend Integration Matrix

This matrix documents the 41 logical frontend views. It is backend integration
documentation only; no frontend implementation is included.

## Public views

| # | View | Backend dependencies | Status |
|---|---|---|---|
| 1 | Landing Page | None | Frontend-owned |
| 2 | Services and Features | `/api/categories`, `/api/departments` | Frontend-owned; public read contracts |
| 3 | How It Works | None | Frontend-owned |
| 4 | About | None | Frontend-owned |
| 5 | Help | None | Frontend-owned |
| 6 | Privacy | None | Frontend-owned; preserve security notices |
| 7 | Accessibility | None | Frontend-owned |
| 8 | Sign In | `POST /api/auth/login`, `GET /api/auth/me` | Backend verified |
| 9 | Citizen Sign Up | `POST /api/auth/register` | Backend verified |
| 10 | Account Recovery | `POST /api/auth/recovery-code`, `POST /api/auth/recover`, `POST /api/auth/sessions` | Backend verified |

## Citizen views

| # | View | Backend dependencies | Status |
|---|---|---|---|
| 11 | Citizen Dashboard | `GET /api/citizen/dashboard` | Backend verified |
| 12 | Easy Report | `POST /api/intake/draft`, `POST /api/intake/clarify` | Backend verified; recommendation-only |
| 13 | Normal Report | `POST /api/grievances`, `POST /api/grievances/{gid}/confirm` | Backend verified |
| 14 | Saathi Report | `POST /api/saathi/consents`, `/draft`, `GET/DELETE /api/saathi/consents/{cid}` | Backend verified |
| 15 | Review and Confirmation | `GET/PATCH /api/grievances/{gid}`, `POST /api/grievances/{gid}/confirm` | Backend verified |
| 16 | Submission Receipt | Confirmation response and `GET /api/grievances/{gid}` | Backend verified |
| 17 | My Grievances | `GET /api/citizen/grievances` | Backend verified |
| 18 | Grievance Details | `GET /api/grievances/{gid}` | Owner/tracking scoped |
| 19 | ProofLock Verification | Grievance detail, feedback and audit fields | Backend verified |
| 20 | Drafts | `GET/PATCH /api/grievances/{gid}` and Setu draft endpoints | Backend verified |
| 21 | Notifications | `GET /api/notifications` | Backend verified; local/mock only |
| 22 | Setu Offline Workspace | `POST /api/setu/sync`, `GET /api/setu/drafts/{draft_id}`, `GET /api/setu/receipts/{operation_id}` | Backend verified |
| 23 | Profile and Settings | `GET/PATCH /api/auth/me`, password and session endpoints | Backend verified |

## Officer views

| # | View | Backend dependencies | Status |
|---|---|---|---|
| 24 | Officer Dashboard | `GET /api/officer/dashboard` | Backend verified |
| 25 | Grievance Queue | `GET /api/officer/queue` | Scope/department verified |
| 26 | Case Workbench | `GET /api/officer/grievances/{gid}/workbench` | Backend verified |
| 27 | Human Review | `GET/POST /api/officer/grievances/{gid}/review` | Delegation verified |
| 28 | Work Orders | Claim, complete, evidence endpoints | Backend verified |
| 29 | RootCause Radar | `GET /api/officer/insights` | Candidate-only baseline |
| 30 | SLA Rescue | `GET /api/officer/insights`, `POST /api/officer/sla/scan` | Deterministic baseline |
| 31 | Officer Notifications | `GET /api/notifications`, acknowledge endpoint | Backend verified |

## Governance views

| # | View | Backend dependencies | Status |
|---|---|---|---|
| 32 | Regional Admin Dashboard | `GET /api/admin/dashboard` | Backend verified |
| 33 | Regional Grievance Queue | `GET /api/admin/grievances` | Jurisdiction scoped |
| 34 | Assignment Oversight | `POST /api/admin/grievances/{gid}/assignment` | Backend verified |
| 35 | Staff and User Management | `GET/PATCH /api/admin/staff`, provisioning, delegations | Backend verified |
| 36 | Department Management | `GET/POST/DELETE /api/admin/departments...` | Backend verified |
| 37 | Geographic Jurisdiction Management | `/geography/*`, service-area endpoints | Reference asset separately required |
| 38 | Category and Policy Governance | `GET/POST /api/admin/categories...` | Backend verified |
| 39 | SLA Configuration | Policy version and `/api/admin/sla-alerts` | Category-backed, no separate arbitrary SLA endpoint |
| 40 | Incident and Escalation Management | `/api/admin/incidents`, incident approve/status endpoints | Backend verified |
| 41 | Regional Analytics/Audit/System Health | Admin dashboard, audit, health endpoints | Backend verified |

## Common contracts

- Canonical API prefix: `/api`.
- Bearer authentication: `Authorization: Bearer <access_token>`.
- Citizen legacy tracking: `citizen_token` request/body or `X-Citizen-Token` only where documented.
- Protected fields must be hidden in public and auditor views.
- Pagination is SQL-backed and uses `page`/`limit` where exposed.
- Mutations must surface 401/403/409/422/503 error details safely.
- Auditor routes are read-only and must not render mutation controls.
- English, Hindi and Marathi language codes are `en`, `hi`, `mr`.
