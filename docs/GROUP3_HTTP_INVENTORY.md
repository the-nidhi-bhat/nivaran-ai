# Group 3 HTTP inventory

Baseline 38f14d1696140b3d0304f8dc6c966e87d1655294 has 91 operations across 86 paths. The verified Group 3 candidate has 108 operations across 103 paths. The unified branch exposes 111 operations across 105 paths, preserving every baseline and Group 3 operation and adding three implemented route pairs. Removed operations: 0.

| Method | Path | Origin |
|---|---|---|
| GET | `/` | Baseline |
| GET | `/api/admin/categories` | Baseline |
| POST | `/api/admin/categories/{category_id}/policy-versions` | Baseline |
| GET | `/api/admin/dashboard` | Baseline |
| GET | `/api/admin/departments` | Baseline |
| POST | `/api/admin/departments/{department_id}/service-areas` | Baseline |
| DELETE | `/api/admin/departments/{department_id}/service-areas/{area_id}` | Baseline |
| GET | `/api/admin/grievances` | Baseline |
| POST | `/api/admin/grievances/{grievance_id}/assignment` | Baseline |
| GET | `/api/admin/health` | Baseline |
| GET | `/api/admin/incidents` | Baseline |
| GET | `/api/admin/sla-alerts` | Baseline |
| GET | `/api/admin/staff` | Baseline |
| PATCH | `/api/admin/staff/{target_user_id}` | Baseline |
| POST | `/api/agent/converse` | Baseline |
| POST | `/api/agent/graph/run` | Baseline |
| POST | `/api/agent/run` | Baseline |
| GET | `/api/auditor/audit` | Baseline |
| GET | `/api/auditor/dashboard` | Baseline |
| POST | `/api/auth/bootstrap-admin` | Baseline |
| POST | `/api/auth/login` | Baseline |
| POST | `/api/auth/logout` | Baseline |
| GET | `/api/auth/me` | Baseline |
| PATCH | `/api/auth/me` | Baseline |
| POST | `/api/auth/password` | Group 3 |
| POST | `/api/auth/recover` | Group 3 |
| POST | `/api/auth/recovery-code` | Group 3 |
| POST | `/api/auth/register` | Baseline |
| GET | `/api/auth/sessions` | Group 3 |
| DELETE | `/api/auth/sessions/{sid}` | Group 3 |
| POST | `/api/auth/staff` | Baseline |
| POST | `/api/auth/staff/{target_user_id}/review-delegations` | Baseline |
| DELETE | `/api/auth/staff/{target_user_id}/review-delegations/{delegation_id}` | Baseline |
| POST | `/api/auth/staff/{target}/authorize-recovery` | Group 3 |
| GET | `/api/categories` | Baseline |
| GET | `/api/citizen/dashboard` | Baseline |
| GET | `/api/citizen/grievances` | Baseline |
| GET | `/api/departments` | Baseline |
| POST | `/api/grievances` | Baseline |
| GET | `/api/grievances/{gid}` | Baseline |
| PATCH | `/api/grievances/{gid}` | Baseline |
| POST | `/api/grievances/{gid}/confirm` | Baseline |
| GET | `/api/grievances/{gid}/evidence` | Baseline |
| POST | `/api/grievances/{gid}/evidence` | Baseline |
| POST | `/api/grievances/{gid}/feedback` | Baseline |
| POST | `/api/incident-groups` | Baseline |
| POST | `/api/incident-groups/approve` | Baseline |
| GET | `/api/incident-groups/{incident_id}` | Baseline |
| POST | `/api/incident-groups/{incident_id}/status` | Baseline |
| POST | `/api/incident-members` | Baseline |
| GET | `/api/incident-members/{incident_id}` | Baseline |
| DELETE | `/api/incident-members/{incident_id}/{grievance_id}` | Baseline |
| POST | `/api/intake/clarify` | Baseline |
| POST | `/api/intake/draft` | Baseline |
| GET | `/api/notifications` | Baseline |
| POST | `/api/notifications` | Baseline |
| GET | `/api/officer/audit` | Baseline |
| GET | `/api/officer/case-memory/{gid}` | Baseline |
| GET | `/api/officer/dashboard` | Baseline |
| GET | `/api/officer/grievances/{gid}/review` | Baseline |
| POST | `/api/officer/grievances/{gid}/review` | Baseline |
| POST | `/api/officer/grievances/{gid}/approve-verified-resolution` | Group 3 |
| POST | `/api/officer/grievances/{grievance_id}/corrective-actions` | Baseline |
| GET | `/api/officer/grievances/{grievance_id}/workbench` | Baseline |
| GET | `/api/officer/insights` | Baseline |
| POST | `/api/officer/notifications/{notification_id}/acknowledge` | Baseline |
| GET | `/api/officer/queue` | Baseline |
| POST | `/api/officer/sla/scan` | Baseline |
| POST | `/api/officer/work-orders/{order_id}/claim` | Baseline |
| POST | `/api/officer/work-orders/{order_id}/complete` | Baseline |
| POST | `/api/officer/work-orders/{order_id}/evidence` | Baseline |
| POST | `/api/private-evidence/cases/{gid}` | Group 3 |
| GET | `/api/private-evidence/{eid}/versions/{version}` | Group 3 |
| GET | `/api/research/cases/{gid}/replay` | Group 3 |
| POST | `/api/research/policy-simulation` | Group 3 |
| GET | `/api/saathi/consent-text` | Group 3 |
| GET | `/api/saathi/consents/{cid}` | Group 3 |
| POST | `/api/saathi/consents` | Group 3 |
| DELETE | `/api/saathi/consents/{cid}` | Group 3 |
| POST | `/api/saathi/consents/{cid}/draft` | Group 3 |
| GET | `/api/setu/receipts/{operation_id}` | Group 3 |
| GET | `/api/setu/drafts/{draft_id}` | Group 3 |
| POST | `/api/setu/sync` | Group 3 |
| GET | `/api/trust/cases/{gid}` | Group 3 |
| POST | `/api/voice/transcribe` | Baseline |
| GET | `/geography/districts` | Baseline |
| GET | `/geography/districts/{district_code}` | Baseline |
| GET | `/geography/districts/{district_code}/subdistricts` | Baseline |
| GET | `/geography/hierarchy/{location}` | Baseline |
| GET | `/geography/localities` | Baseline |
| GET | `/geography/localities/{locality_code}` | Baseline |
| GET | `/geography/municipalities` | Baseline |
| GET | `/geography/pin-mappings` | Baseline |
| GET | `/geography/pin-mappings/{pincode}` | Baseline |
| GET | `/geography/pri-bodies` | Baseline |
| GET | `/geography/pri-bodies/{pri_code}` | Baseline |
| GET | `/geography/regions` | Baseline |
| GET | `/geography/regions/{region_code}` | Baseline |
| GET | `/geography/search` | Baseline |
| GET | `/geography/states/{state_code}/districts` | Baseline |
| GET | `/geography/states/{state_code}/localities` | Baseline |
| GET | `/geography/states/{state_code}/subdistricts` | Baseline |
| GET | `/geography/subdistricts` | Baseline |
| GET | `/geography/subdistricts/{subdistrict_code}` | Baseline |
| GET | `/geography/subdistricts/{subdistrict_code}/localities` | Baseline |
| GET | `/geography/ulb-wards` | Baseline |
| GET | `/geography/ulb-wards/{ward_code}` | Baseline |
| POST | `/geography/validate-incident-location` | Baseline |
| GET | `/geography/village-mappings` | Baseline |
| GET | `/geography/village-mappings/{village_code}` | Baseline |
| GET | `/health` | Baseline |
