# NIVARAN V4 — Frontend Final Handover

Author: Arati Patil (VOX4RA)
Audience: Nidhi Bhatt (`nidhiibhatt`)
Branch: `feat/v4-arati-public-citizen` (published to `origin`, no merge into `main`)
Date: 2026-12-07

## 1. Status at handover

| Item | State |
| --- | --- |
| Branch | `feat/v4-arati-public-citizen` |
| Published HEAD | `e98895c` — `feat(citizen): complete V4 tracking, ProofLock, Setu and account workflows` |
| Previous citizen commit | `fe7e4ec` — `feat(citizen): implement V4 public portal and confirmed grievance reporting` |
| Auditor commit on branch | `c62cfe5` — `feat(auditor): implement V4 read-only accountability and verification portal` |
| Regional admin commit on branch | `33ebbe8` — `feat(admin): implement V4 regional governance and administrative workspace` |
| Working tree | Clean |
| Upstream | `origin/feat/v4-arati-public-citizen` at `e98895c` |
| Typecheck | Pass (`tsc --noEmit`) |
| Production build | Pass |
| Consolidated QA | Pass (see section 6) |

The branch was pushed with a normal `git push`. No force-push and no merge into a protected branch were performed. Git printed non-fatal `failed to delete .git/worktrees/...` warnings from stale worktree pruning during the commit; the commit and push both succeeded.

## 2. What was completed in this phase

### 2.1 Citizen Phase 2 modules (new)

| Area | Route | What it does |
| --- | --- | --- |
| My Grievances | `/citizen/grievances` | Backend-paginated list from `/api/citizen/grievances`, status filter, client-side search over the loaded page, pending-action labels, draft/track links |
| Notifications | `/citizen/notifications` | `/api/notifications?channel=citizen_portal`, event labels, delivery-state badge, links to `/track` |
| Profile and Settings | `/citizen/profile` | Display name, preferred language, residence restore/edit with `PATCH /api/auth/me`, security/logout links |
| Setu Offline | `/citizen/setu` | Offline IndexedDB drafts, protected-category block, idempotent create/edit/confirm through `/api/setu/sync`, explicit confirmation, server reconciliation |
| Track / ProofLock | `/track` | Resolved, partially-resolved and not-resolved verdicts; explanation, dispute reason, citizen confirmation; work orders, SLA, resolution contract, audit timeline |

### 2.2 Files

New:
- `frontend/app/citizen/grievances/page.tsx`
- `frontend/app/citizen/notifications/page.tsx`
- `frontend/app/citizen/profile/page.tsx`
- `frontend/app/citizen/setu/page.tsx`
- `frontend/components/citizen/SetuOffline.tsx`
- `frontend/e2e/citizen-phase2.spec.ts`

Modified:
- `frontend/app/track/page.tsx`
- `frontend/components/citizen/CitizenShell.tsx`
- `frontend/components/citizen/portal-copy.ts`
- `frontend/lib/citizen-copy.ts`
- `frontend/lib/citizen-portal.ts`
- `frontend/lib/offline.ts`

### 2.3 Correctness guards added in this phase

- Feedback always targets the newest completion assertion: `resolution_contract.latest_assertion.work_order_id ?? work_orders.at(-1)`. The earlier "last COMPLETED work order" fallback was removed so corrective or superseded orders are never reused.
- The Track page refuses to send feedback after an uncertain or stale refresh until the citizen reloads.
- Setu confirm requires a matching synchronized snapshot and no dirty editor; a changed server version triggers a fetch of `GET /api/setu/drafts/{draft_id}` and loads the authoritative server content for review.
- Confirmed Setu drafts are read-only on the device (edit, save and fields disabled; guarded in persistence and UI).
- Offline draft storage no longer holds `request_id` or `request_secret`.
- Sensitive/identity-protecting categories are blocked from device storage in both the save and synchronization paths.
- Profile residence restore cannot overwrite a newer user selection (`touchedRef`).
- Notification badges show backend delivery state, explicitly not a read status.
- "My Drafts" navigation goes to `/citizen/dashboard#drafts`.

## 3. Commits

```
e98895c feat(citizen): complete V4 tracking, ProofLock, Setu and account workflows
fe7e4ec feat(citizen): implement V4 public portal and confirmed grievance reporting
c62cfe5 feat(auditor): implement V4 read-only accountability and verification portal
33ebbe8 feat(admin): implement V4 regional governance and administrative workspace
```

`e98895c` contains 12 files, 1139 insertions and 35 deletions.

## 4. Run it locally

### 4.1 Normal development (default API base `http://127.0.0.1:8000`)

Backend:
```
python -m uvicorn app.main:app --app-dir backend --reload
```
Frontend:
```
cd frontend
npm install
npm run dev
```
Open `http://localhost:3000`. Configure the API base with `NEXT_PUBLIC_NIVARAN_API_BASE` if it is not `http://127.0.0.1:8000`. The service worker and offline flows require a production build (`npm run build` then `npm start`), not `npm run dev`.

### 4.2 Reproduce the isolated QA environment

The QA suite runs against the synthetic fixture on port `8124`, not the 8000 backend.

```
# terminal 1 — synthetic fixture (creates test-results/officer-v4-<hex>/browser-input.json)
.venv\Scripts\python.exe frontend\e2e\officer-v4\serve_fixture.py

# terminal 2 — frontend build bound to the fixture API
cd frontend
$env:NEXT_PUBLIC_NIVARAN_API_BASE='http://127.0.0.1:8124'
npm run build
npm run start -- -p 3000

# terminal 3 — tests
cd frontend
$env:PHASE1_FIXTURE='C:\...\test-results\officer-v4-<hex>\browser-input.json'
$env:E2E_BASE_URL='http://127.0.0.1:3000'
npx playwright test e2e/citizen-phase2.spec.ts --project chromium
```

Important: `NEXT_PUBLIC_NIVARAN_API_BASE` is inlined at build time. After QA, rebuild without it (or delete `.next`) so the local app points at the default `http://127.0.0.1:8000`. The repository's current `.next` was rebuilt with the default at the end of this session.

## 5. Exact QA commands and results

Run on 2026-12-07 against a fresh synthetic fixture per group and a production build bound to `http://127.0.0.1:8124`.

| Command | Result |
| --- | --- |
| `npx playwright test e2e/phase1-account-geography.spec.ts e2e/citizen-preview.spec.ts e2e/citizen-phase2.spec.ts --project chromium --reporter=line` | 9 passed (50.9s) |
| `npx playwright test e2e/regional-admin.spec.ts --project chromium --reporter=line` | 2 passed (19.2s) |
| `npx playwright test e2e/auditor.spec.ts --project chromium --reporter=line` | 2 passed (15.3s) |
| `node e2e/officer-v4/check.cjs "<fixture>/browser-input.json"` | 6 PASS lines, exit 0 |
| `npm run typecheck` | Pass |
| `npm run build` | Pass |

Screenshot capture rerun (fresh fixtures, stable output directories):
- `e2e/citizen-phase2.spec.ts` → 3 passed (12.7s)
- `e2e/regional-admin.spec.ts` → 2 passed (19.4s)

The officer script reported PASS for:
- responsive queue and localization at 320px, 390px and 768px;
- the officer workflow (certificates, protected review, corrective order, claim, evidence conflicts, completion and citizen verification);
- intelligence (retrieval and mode, incident identity and scope, real and simulated SLA, idempotent escalation, trust ledger, notification acknowledgement);
- production officer regression at 1672px, 320px, 390px and 768px, including real sessions, scope, navigation, metrics, evidence, queue controls and server logout.

## 6. Coverage against the requested checks

| Requested check | Where it is covered | Result |
| --- | --- | --- |
| Positive ProofLock | Officer `closedCase` completion + citizen verification; auditor ProofLock screenshot | Pass |
| Partial ProofLock | Citizen track on `disputedCase`; officer `evidenceCase`; `PARTIALLY_RESOLVED` copy | Pass |
| Unresolved ProofLock | Officer disputed-resolution / corrective flow; feedback `not_resolved` backend path | Pass |
| Corrective-order verification | Officer workflow (corrective order, claim, completion, citizen verification); regional admin assignment | Pass |
| Setu retry and idempotency | `citizen-phase2.spec.ts` API test: same `operation_id` returns the same grievance and receipt; changed payload returns `conflict` / `operation_payload_changed`; owner GET works; officer sync is 403 | Pass |
| Role restrictions | Regional admin (citizen/officer rejected), auditor (citizen/officer rejected), citizen preview (staff cannot load citizen workspace) | Pass |
| Citizen ownership | Owner-only Saathi draft; regional admin outside case returns 0; Setu stranger GET is 404 | Pass |
| Trilingual en/hi/mr | Phase 1 language switching; regional admin Marathi mobile; citizen portal copy | Pass |
| Mobile and desktop layouts | Citizen 390/1440; regional admin 320/390/768/1440; officer 320/390/768/1672 | Pass |

## 7. Screenshots (local artifacts, not committed)

Stable copies are under `test-results/v4-final/`:

- `citizen/citizen-phase2-*/` — `my-grievances`, `notification-center`, `profile-and-settings`, `setu-offline`, and the disputed-case track view at `390` and `1440` widths.
- `regional-admin/.../regional-admin-desktop.png`, `regional-admin-marathi-mobile.png`.
- `auditor/auditor-desktop.png`, `auditor-marathi-mobile.png`, `auditor-prooflock-desktop.png`.
- `officer-command-center/` — `desktop-dashboard`, `desktop-queue`, `mobile-dashboard`, `mobile-queue`, `case-workbench`, `case-memory`, `prooflock`, `work-orders`, `policy-certificate`, `human-review`, `incident-evidence`, `rootcause-radar`, `sla-rescue`, `trust-trail`, `notifications`.

## 8. Frontend API surface used

- `GET /api/citizen/grievances?limit=&page=&status=`
- `GET /api/grievances/{id}` (account owner or `X-Citizen-Token`)
- `POST /api/grievances/{id}/feedback` (`resolved` | `partial` | `not_resolved`, optional `dispute_reason`, `work_order_id`, `note`)
- `GET /api/notifications?channel=citizen_portal`
- `POST /api/setu/sync`
- `GET /api/setu/drafts/{draft_id}`
- `GET /api/categories`, `GET /api/departments`
- Account/auth endpoints behind `accountRequest` (`PATCH /api/auth/me`, sign-out, security/recovery)

No route names were invented. Where the backend does not expose a capability, the UI states the limitation and does not fake it.

## 9. Backend dependencies and unresolved gaps

These are real current gaps; the frontend degrades honestly rather than pretending.

1. No citizen read/acknowledgement status for notifications. The UI shows the delivery badge and states that acknowledgement is not yet supported.
2. No server-side grievance search. Search covers only the loaded page; the UI says so.
3. Officer assignee names and evidence file contents are not exposed to citizens. Track shows recorded assertion metadata and states that files are not exposed.
4. No sensitive/identity-hidden Setu storage. Device storage and synchronization are blocked client-side for those categories; server-side enforcement is still required as defence in depth.
5. Known response-level redaction issue in the backend. Do not use real citizen data until it is fixed and verified.
6. No incident-group or cross-case merge workflow in the citizen UI beyond what the backend exposes.

## 10. Fully tested vs implementation-only vs unavailable

Fully tested end to end (this QA): citizen Phase 2 pages, ProofLock resolved/partial/disputed tracks, Setu create/edit/confirm with retry and ownership, profile update, notifications display, role restrictions, ownership scoping, en/hi/mr copy, responsive layouts; regional admin governance/oversight/operations; auditor read-only verification; officer command center and intelligence; auth/geography flows.

Implementation present and manually/indirectly exercised, but not a dedicated E2E path: residence edit + save through the browser (the restore path and API are covered), offline draft reload after a full page restart, and the corrective-order UI when the latest assertion is superseded (the guard and latest-assertion selection are unit-level logic exercised by the officer flow).

Unavailable because the backend does not expose it: citizen notification acknowledgement, server-side grievance search, officer names/evidence files for citizens, and sensitive/identity-hidden Setu storage.

## 11. Known test limitations

- `frontend/e2e/lifecycle.spec.ts` is stale: it logs in as `accept-officer9`/`accept-admin` with a different password, expects port 8000 and selectors such as `#complaint-description` that no longer exist. `scripts/provision_demo_accounts.py` provisions different accounts and password (`Nivaran synthetic account 2026!`). Do not treat its failure as a V4 regression.
- `frontend/tests/*.spec.ts` (officer-e2e, officer-functional, citizen-functional, accessibility-regressions, setu-offline) use an older `NIVARAN_DEMO_ADMIN_KEY`/8002 setup and are not aligned with the isolated fixture.
- These suites were excluded, not weakened. The fixture-aligned suites in section 5 are the reliable regression set.

## 12. Guidance for Nidhi

1. Read this document, then `docs/CITIZEN_V4_TRANSFER.md`, `docs/API_CONTRACT.md` and `docs/SECURITY_AND_TRUST.md`.
2. Check out `feat/v4-arati-public-citizen` at `e98895c` and confirm `git status` is clean.
3. Reproduce section 4 and run the section 5 commands with a fresh fixture per group. Do not reuse one fixture across mutation-heavy suites (officer, regional admin, auditor), because they create policies, incidents, work orders and feedback.
4. Inspect `test-results/v4-final/` for the current desktop/mobile screenshots.
5. Preserve the safety guards: never auto-close sensitive or identity-protected cases, never let an LLM override deterministic policy or citizen confirmation, never store credentials with offline drafts, and keep confirmed Setu drafts read-only.
6. Preferred follow-ups (backend-dependent): server-side sensitive/identity-hidden Setu storage, notification read status, server-side grievance search, and exposing officer display names without leaking private data. Until then, keep the honest UI notices.
7. The synthetic fixture and its accounts are demonstration data only. Do not send email/WhatsApp, trigger mock webhook IDs, or use real citizen data (especially until the response-level redaction issue is fixed).

## 13. Session checklist

- Changed files: see section 2.2.
- Commands run and results: section 5 (all pass).
- Current working features: sections 2 and 6.
- Unfinished items: section 9 (backend-dependent) and the implementation-only paths in section 10.
- API/schema changes: none on the backend; the frontend only consumes existing routes (section 8).
- Blockers/next steps: backend gaps in section 9; optional follow-ups in section 12.
- Branch/commit status: `feat/v4-arati-public-citizen` at `e98895c`, clean, pushed, not merged.
