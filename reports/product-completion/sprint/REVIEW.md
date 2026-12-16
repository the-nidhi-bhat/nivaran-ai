# Windows review · 16 December 2026

Open [Explore Demo](http://127.0.0.1:3320/portals). Choose Launch Demo for a synthetic role. No real government assignment or dispatch is available.

The figures below describe the earlier candidate. See the [follow-up review](../closure/REVIEW.md) for the updated ledger and remaining gates.

## Route register

The Brave sweep checked 21 routes in English, Hindi and Marathi at 390, 768 and 1440 pixels. No page-width or heading overflow was reported. The checks included nonempty headings and Devanagari characters in translated headings. They do not verify every string, conditional dialog or screen reader announcement. Screenshots remain private on the review computer. Routes share navigation and workspace styling. The tracking, demo and registration pages were captured again after styling changes. Regional lookup was checked separately.

Route | Local captures | Finding | Change | Functional evidence
---|---|---|---|---
/ | [Before](initial/home.png) · [Desktop](after/home.png) · [Hindi mobile](hi/home.png) · [Marathi tablet](mr/home.png) | Static lead image | Five-photo carousel with fixed text, keyboard and touch controls | gallery-review-17 and accessibility
/portals | [Before](initial/portals.png) · [Desktop](after/portals.png) · [Hindi mobile](hi/portals.png) · [Marathi tablet](mr/portals.png) | Manual account lookup | Role cards pair normal sign-in and isolated local launch | auth25
/login | [Before](initial/login.png) · [Desktop](after/login.png) · [Hindi mobile](hi/login.png) · [Marathi tablet](mr/login.png) | Static side artwork | Shared compact gallery and clearer role navigation | phase1 and gallery-review-17
/register | [Before](initial/register.png) · [Desktop](after/register.png) · [Hindi mobile](hi/register.png) · [Marathi tablet](mr/register.png) | Static artwork and unclear scope | Shared gallery and explicit assignment boundary | nat18 and gallery-review-17
/track | [Before](initial/track.png) · [Desktop](after/track.png) · [Hindi mobile](hi/track.png) · [Marathi tablet](mr/track.png) | Weak verification hierarchy | Tinted heading and grouped search form | citizen-phase2
/about | [Before](initial/about.png) · [Desktop](after/about.png) · [Hindi mobile](hi/about.png) · [Marathi tablet](mr/about.png) | Uniform introductory block | Split image and introduction | public accessibility scan
/help | [Before](initial/help.png) · [Desktop](after/help.png) · [Hindi mobile](hi/help.png) · [Marathi tablet](mr/help.png) | Dense service introduction | Responsive guide and common navigation | footer shortcuts
/how-it-works | [Before](initial/how-it-works.png) · [Desktop](after/how-it-works.png) · [Hindi mobile](hi/how-it-works.png) · [Marathi tablet](mr/how-it-works.png) | Dense service introduction | Split guide and compact heading | public accessibility scan
/setu | [Before](initial/setu.png) · [Desktop](after/setu.png) · [Hindi mobile](hi/setu.png) · [Marathi tablet](mr/setu.png) | Offline distinction needed | Shared service guide treatment | route render and citizen-phase2 for draft flow
/account/recovery | [Before](initial/account-recovery.png) · [Desktop](after/account-recovery.png) · [Hindi mobile](hi/account-recovery.png) · [Marathi tablet](mr/account-recovery.png) | Inconsistent sign-in context | Shared account typography and field spacing | phase1
/account/security | [Before](initial/account-security.png) · [Desktop](after/account-security.png) · [Hindi mobile](hi/account-security.png) · [Marathi tablet](mr/account-security.png) | Dense session information | Shared account typography and field spacing | phase1 regular session only
/account/staff | [Before](initial/account-staff.png) · [Desktop](after/account-staff.png) · [Hindi mobile](hi/account-staff.png) · [Marathi tablet](mr/account-staff.png) | Assignment scope unclear | Visible geographic boundary and account spacing | regional
/citizen | [Before](initial/citizen.png) · [Desktop](after/citizen.png) · [Hindi mobile](hi/citizen.png) · [Marathi tablet](mr/citizen.png) | Recording could only be stopped | Cancel and release tracks, display location scope | speech18 and nat18
/citizen/dashboard | [Before](initial/citizen-dashboard.png) · [Desktop](after/citizen-dashboard.png) · [Hindi mobile](hi/citizen-dashboard.png) · [Marathi tablet](mr/citizen-dashboard.png) | Stacked information cards | Wider screens can place shorter sections side by side | citizen-preview
/citizen/grievances | [Before](initial/citizen-grievances.png) · [Desktop](after/citizen-grievances.png) · [Hindi mobile](hi/citizen-grievances.png) · [Marathi tablet](mr/citizen-grievances.png) | Unclear section hierarchy | Teal workspace heading and shared form styling | citizen-phase2
/citizen/notifications | [Before](initial/citizen-notifications.png) · [Desktop](after/citizen-notifications.png) · [Hindi mobile](hi/citizen-notifications.png) · [Marathi tablet](mr/citizen-notifications.png) | Sparse notification view | Shared citizen hierarchy and focus treatment | citizen-phase2
/citizen/profile | [Before](initial/citizen-profile.png) · [Desktop](after/citizen-profile.png) · [Hindi mobile](hi/citizen-profile.png) · [Marathi tablet](mr/citizen-profile.png) | Dense profile fields | Shared citizen heading and geographic boundary | citizen-phase2
/citizen/setu | [Before](initial/citizen-setu.png) · [Desktop](after/citizen-setu.png) · [Hindi mobile](hi/citizen-setu.png) · [Marathi tablet](mr/citizen-setu.png) | Offline view indistinct | Shared citizen heading and form controls | citizen-phase2
/admin | [Before](initial/admin.png) · [Desktop](after/admin.png) · [Hindi mobile](hi/admin.png) · [Marathi tablet](mr/admin.png) | False regional data warning | Public reference lookup and distinct metrics | regional and section-review-19
/auditor | [Before](initial/auditor.png) · [Desktop](after/auditor.png) · [Hindi mobile](hi/auditor.png) · [Marathi tablet](mr/auditor.png) | Dense overview | Responsive metrics and distinct teal header | auditor and sections16
/officer | [Before](initial/officer.png) · [Desktop](after/officer.png) · [Hindi mobile](hi/officer.png) · [Marathi tablet](mr/officer.png) | Synthetic code produced district lookup failure | Retain scope label, distinguish metric categories | officer regression and sections16

## Conditional sections

Enter selected the sidebar item and changed its current-page state. Each row links to the subsequent English desktop, Hindi phone and Marathi tablet captures. The baseline is the parent dashboard. Matching before captures for individual tabs were unavailable. Active navigation alone cannot prove each record mutation. The officer heading remains the workspace name across sections.

Portal | Section | Captures | Horizontal overflow in pixels
---|---|---|---
admin | Dashboard | [en](sections-en/admin-00.png) · [hi](sections-hi/admin-00.png) · [mr](sections-mr/admin-00.png) | 0, 0, 0
admin | Grievance Management | [en](sections-en/admin-01.png) · [hi](sections-hi/admin-01.png) · [mr](sections-mr/admin-01.png) | 0, 0, 0
admin | Case Oversight | [en](sections-en/admin-02.png) · [hi](sections-hi/admin-02.png) · [mr](sections-mr/admin-02.png) | 0, 0, 0
admin | User and Officer Management | [en](sections-en/admin-03.png) · [hi](sections-hi/admin-03.png) · [mr](sections-mr/admin-03.png) | 0, 0, 0
admin | Departments | [en](sections-en/admin-04.png) · [hi](sections-hi/admin-04.png) · [mr](sections-mr/admin-04.png) | 0, 0, 0
admin | Geographic Jurisdictions | [en](sections-en/admin-05.png) · [hi](sections-hi/admin-05.png) · [mr](sections-mr/admin-05.png) | 0, 0, 0
admin | Categories | [en](sections-en/admin-06.png) · [hi](sections-hi/admin-06.png) · [mr](sections-mr/admin-06.png) | 0, 0, 0
admin | Policy Management | [en](sections-en/admin-07.png) · [hi](sections-hi/admin-07.png) · [mr](sections-mr/admin-07.png) | 0, 0, 0
admin | SLA Configuration | [en](sections-en/admin-08.png) · [hi](sections-hi/admin-08.png) · [mr](sections-mr/admin-08.png) | 0, 0, 0
admin | Incidents | [en](sections-en/admin-09.png) · [hi](sections-hi/admin-09.png) · [mr](sections-mr/admin-09.png) | 0, 0, 0
admin | Escalations | [en](sections-en/admin-10.png) · [hi](sections-hi/admin-10.png) · [mr](sections-mr/admin-10.png) | 0, 0, 0
admin | Analytics | [en](sections-en/admin-11.png) · [hi](sections-hi/admin-11.png) · [mr](sections-mr/admin-11.png) | 0, 0, 0
admin | Audit Logs | [en](sections-en/admin-12.png) · [hi](sections-hi/admin-12.png) · [mr](sections-mr/admin-12.png) | 0, 0, 0
admin | System Health | [en](sections-en/admin-13.png) · [hi](sections-hi/admin-13.png) · [mr](sections-mr/admin-13.png) | 0, 0, 0
auditor | Auditor Dashboard | [en](sections-en/auditor-00.png) · [hi](sections-hi/auditor-00.png) · [mr](sections-mr/auditor-00.png) | 0, 0, 0
auditor | Audit Explorer | [en](sections-en/auditor-01.png) · [hi](sections-hi/auditor-01.png) · [mr](sections-mr/auditor-01.png) | 0, 0, 0
auditor | Grievance Oversight | [en](sections-en/auditor-02.png) · [hi](sections-hi/auditor-02.png) · [mr](sections-mr/auditor-02.png) | 0, 0, 0
auditor | Trust Trail | [en](sections-en/auditor-03.png) · [hi](sections-hi/auditor-03.png) · [mr](sections-mr/auditor-03.png) | 0, 0, 0
auditor | Policy Decision Certificates | [en](sections-en/auditor-04.png) · [hi](sections-hi/auditor-04.png) · [mr](sections-mr/auditor-04.png) | 0, 0, 0
auditor | ProofLock Verification | [en](sections-en/auditor-05.png) · [hi](sections-hi/auditor-05.png) · [mr](sections-mr/auditor-05.png) | 0, 0, 0
auditor | Human Review Decisions | [en](sections-en/auditor-06.png) · [hi](sections-hi/auditor-06.png) · [mr](sections-mr/auditor-06.png) | 0, 0, 0
auditor | Incident Evidence | [en](sections-en/auditor-07.png) · [hi](sections-hi/auditor-07.png) · [mr](sections-mr/auditor-07.png) | 0, 0, 0
auditor | SLA and Escalation Audit | [en](sections-en/auditor-08.png) · [hi](sections-hi/auditor-08.png) · [mr](sections-mr/auditor-08.png) | 0, 0, 0
auditor | Evidence Integrity | [en](sections-en/auditor-09.png) · [hi](sections-hi/auditor-09.png) · [mr](sections-mr/auditor-09.png) | 0, 0, 0
auditor | System Health | [en](sections-en/auditor-10.png) · [hi](sections-hi/auditor-10.png) · [mr](sections-mr/auditor-10.png) | 0, 0, 0
officer | Dashboard | [en](sections-en/officer-00.png) · [hi](sections-hi/officer-00.png) · [mr](sections-mr/officer-00.png) | 0, 0, 0
officer | Grievance Queue | [en](sections-en/officer-01.png) · [hi](sections-hi/officer-01.png) · [mr](sections-mr/officer-01.png) | 0, 0, 0
officer | Case Workbench | [en](sections-en/officer-02.png) · [hi](sections-hi/officer-02.png) · [mr](sections-mr/officer-02.png) | 0, 0, 0
officer | Policy Decision Certificate | [en](sections-en/officer-03.png) · [hi](sections-hi/officer-03.png) · [mr](sections-mr/officer-03.png) | 0, 0, 0
officer | Human review | [en](sections-en/officer-04.png) · [hi](sections-hi/officer-04.png) · [mr](sections-mr/officer-04.png) | 0, 0, 0
officer | Work Orders | [en](sections-en/officer-05.png) · [hi](sections-hi/officer-05.png) · [mr](sections-mr/officer-05.png) | 0, 0, 0
officer | ProofLock 2.0 | [en](sections-en/officer-06.png) · [hi](sections-hi/officer-06.png) · [mr](sections-mr/officer-06.png) | 0, 0, 0
officer | Case memory | [en](sections-en/officer-07.png) · [hi](sections-hi/officer-07.png) · [mr](sections-mr/officer-07.png) | 0, 0, 0
officer | RootCause Radar | [en](sections-en/officer-08.png) · [hi](sections-hi/officer-08.png) · [mr](sections-mr/officer-08.png) | 0, 0, 0
officer | Incident Evidence Card | [en](sections-en/officer-09.png) · [hi](sections-hi/officer-09.png) · [mr](sections-mr/officer-09.png) | 0, 0, 0
officer | SLA Rescue | [en](sections-en/officer-10.png) · [hi](sections-hi/officer-10.png) · [mr](sections-mr/officer-10.png) | 0, 0, 0
officer | Trust Trail | [en](sections-en/officer-11.png) · [hi](sections-hi/officer-11.png) · [mr](sections-mr/officer-11.png) | 0, 0, 0
officer | Notifications | [en](sections-en/officer-12.png) · [hi](sections-hi/officer-12.png) · [mr](sections-mr/officer-12.png) | 0, 0, 0
officer | Profile and Settings | [en](sections-en/officer-13.png) · [hi](sections-hi/officer-13.png) · [mr](sections-mr/officer-13.png) | 0, 0, 0

## Control evidence

The original inventory had 426 references. The current inventory has 433. Matching the same complete JSX control within the same file removed six repetitions. The previous [ledger](../closure/baseline.tsv) contained 427 groups. 200 have individually mapped successful exercises. 199 linked groups lack individual proof. 28 groups have no route in the static import graph. Dynamic menus, form wrappers and their inputs can represent several states or one user action. These counts are a conservative source mapping, not a claim of exhaustive behavioral coverage.

## Final run

The isolated production candidate in `reports/acceptance-run/release21` matched all 111 application TypeScript and CSS files. The runner used a separate directory for the production build and the original fixture source. It allowed up to 420 seconds for fixture startup after a previous startup timeout. Application assertions and the 12-second interaction timeout were unchanged.

- `npm run typecheck` and `npm run build` passed.
- The uninterrupted Windows run `run-20261216-081831-7581853f` exited 0. It passed 2 lifecycle, 5 account and geography, 3 citizen phase two, 3 citizen preview, 2 regional, 2 auditor and 2 accessibility tests. The standalone officer regression passed at 320, 390, 768 and 1672 pixels.
- `python -m unittest scripts.test_local_review` passed 4 tests with backend on PYTHONPATH. The bridge rejected an expired handle, a database with unrelated reference rows, disallowed operations and disabled or production configurations.
- `node e2e/review-local.cjs` in Brave passed all four roles, refresh, sign-out, simulated client expiry, denial of cross-role dashboard access and a fresh tab without the matching identifier. Browser expiry was simulated. The expiry interval was not shortened. Local HTTP probes returned 204 for an allowed check and 404 for wrong origin, wrong host, missing CSRF header, cross-site metadata and missing internal key.
- `node e2e/interaction-review.cjs` and `node e2e/reference-review.cjs` passed national search recovery and additional geographic and keyboard controls. The first navigation test selected a hidden link in the shared header. The account-only rerun targeted the visible role form and passed. The links to all 201 local screen captures were checked.
- The new review endpoints are `POST /api/local-review` on the development web host and `POST /_review` on the local wrapper. The accepted FastAPI application and database schema remain unchanged. Only loopback ports 3320 and 8320 are required.

## Verification and limits

The isolated release16 run and the release20 repeat each passed 19 Playwright tests plus the standalone officer regression at four widths. A previous release20 run timed out navigating to Audit Explorer. The repeat used the same production build and unchanged assertions. Test labels refer to local logs in reports/acceptance-run. The authentication, browser and speech scripts live in frontend/e2e. Historical evidence remains in the preceding candidate.

The missing faster-whisper package was installed in the local environment. The small cached model transcribed a generated 6.41-second English recording. The browser test passed denied permission, manual typing, Web Audio input, cancellation, recording, consent, real transcription and edited transfer. The citizen preview suite tested an unavailable transcription endpoint. Local eSpeak NG samples in Hindi and Marathi returned editable transcripts from the real model with substantial word errors. They cannot establish accuracy for real speakers. Physical input remains unverified.

Nationwide registration returned HTTP 201. The test verified populated district and locality on the signed-in profile, prepared a Goa incident and switched languages without submission. It sampled Andhra Pradesh, Chandigarh and Goa. An empty national lookup recovered with a verified selection from multiple results for 603. The regional screen rendered three PIN entries and one village entry. All four Easy Mode destinations opened by keyboard. Exhaustive hierarchy and assignment combinations remain unverified.

The private Langfuse receipt, independent holdout boundary and release gates remain unchanged. No native-speaker review, sign-off or release approval is implied.
