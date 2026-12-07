# V4 Regional Administrator integration

Open `/admin` with an active regional administrator account. `AccountGate` verifies the server role with `/api/auth/me`. The workspace obtains its jurisdiction and scoped counts from `/api/admin/dashboard`. Sign-out revokes the current server session. Credential management and staff provisioning use the existing Phase 1 routes.

## Navigation and components

- `RegionalAdmin.tsx` owns the responsive shell, authenticated identity, current module, notification entry point, and selected grievance.
- `Grievances.tsx` uses the regional register plus paginated operational work order metadata. Case oversight reuses the officer workspace, Case Memory, Trust Trail, and policy certificate. Protected location and identity fields are withheld in the register. The backend authorizes every case read and mutation.
- `Governance.tsx` provides direct staff administration, department service areas, geographic references, Category Master, and scoped policy versions. The geographic selector uses independent form state. The frontend rejects an obvious scope mismatch and the backend validates authoritative ancestry and delegated authority.
- `Overview.tsx` builds dashboards and accessible counts from scoped summaries and complete case pages. A totals change or repeated case during traversal causes a retryable error. Local date, reported-locality, and department filters apply to the complete authorized result set after server search, status, and category filters. Date boundaries and monthly trends use UTC.
- `Operations.tsx` uses the scoped incident and SLA records alongside existing Radar, Incident Evidence Card, SLA Rescue and Notifications components. Simulated SLA results cannot be persisted. Manual incident coordination retains independent grievance IDs and verification lifecycles.
- The civic banner reuses `officer-vidhana-soudha.jpg` by iMahesh, cropped with a navy overlay. Attribution and CC BY-SA 4.0 source are recorded in [Officer V4 Design System](OFFICER_V4_DESIGN_SYSTEM.md).

## Existing API routes

| Workflow | Verified contract |
| --- | --- |
| Regional summary and list | GET `/api/admin/dashboard`, `/api/admin/grievances`; GET `/api/officer/dashboard`, `/api/officer/queue`, `/api/officer/insights` |
| Case oversight | GET `/api/officer/grievances/{id}/workbench` and `/api/trust/cases/{id}`; POST `/api/admin/grievances/{id}/assignment`; existing authorized officer workspace case operations |
| Staff | GET and PATCH `/api/admin/staff` and `/api/admin/staff/{id}`; POST `/api/auth/staff` and `/api/auth/staff/{id}/authorize-recovery` |
| Departments and scope | GET `/api/admin/departments`; POST and DELETE existing department service-area routes; GET `/geography/...` |
| Category and policy | GET `/api/admin/categories`; POST `/api/admin/categories/{id}/policy-versions` |
| Incidents | GET `/api/admin/incidents`; existing incident candidate approval, incident groups, members and status routes |
| Escalations and notifications | GET `/api/admin/sla-alerts` and `/api/notifications`; POST `/api/officer/sla/scan` and notification acknowledgement |
| Audit and system health | GET `/api/officer/audit` and `/api/admin/health`; the case ledger supplies applicable recorded decision certificates |

The department catalog and Category Master are read-only. Staff updates support activation and delegated limits. Scope and department are set during provisioning; the staff PATCH contract exposes no reassignment fields. Case assignment is a separate operation for open work orders. Service-area revocation is limited to the creator by the backend. Policy versions become current when created and affect future confirmations. Historical policy records, effective dates, and regional governance audit history have no read API. The case incident location filter uses the authorized response's reported locality label; the register does not expose canonical incident identifiers. The health card checks geography separately from authorization-schema readiness. Set `NATIONAL_DB_PATH` to the approved frozen V2 snapshot for nationwide coverage. The isolated fixture provides limited test coverage.

The dashboard distinguishes closed cases from citizen-verified resolutions. There is no regional aggregate of verified resolutions, corrective work, historical SLA compliance, or incident trends in the current API. Counts of visible assigned work orders exclude completed work and omit withheld assignee identities. Operational audit and escalation lists use the server's 200-record limit. The future Auditor Portal remains separate.

## Browser QA

Run the isolated backend fixture and production frontend as in [Phase 1 integration](V4_PHASE1_INTEGRATION.md). Set `PHASE1_FIXTURE` and `E2E_BASE_URL`, then run `npx playwright test e2e/regional-admin.spec.ts --project chromium` from `frontend`. Use a fresh isolated fixture for repeating mutation suites. Test output and fixture credentials are local artifacts.
