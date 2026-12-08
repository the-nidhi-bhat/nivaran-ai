# Citizen frontend preview handoff

The preview is isolated under test-results/citizen-preview and is ignored by Git. Its source baseline is Auditor commit c62cfe52dd6d33384f11a020fb4052c7d981cea2. It must be transferred to the approved citizen branch after the team confirms its base.

## Preview source

- app/page.tsx, app/home-copy.ts and app/public.css
- app/citizen/page.tsx and app/citizen/dashboard/page.tsx
- app/track/page.tsx
- components/citizen/CitizenShell.tsx, VoiceRecorder.tsx, SaathiPanel.tsx, portal-copy.ts, and portal.css
- components/shared/ServiceGuide.tsx
- lib/citizen-portal.ts, offline.ts, and service-guides.ts
- e2e/citizen-preview.spec.ts

The header, guide content, V4 primitives, voice endpoint adapter, geographic selector, authenticated role guard, and licensed civic photograph come from the existing repository. The requested homepage reference was unavailable. The preview uses the supplied palette and existing photograph without claiming reference matching.

## Verified endpoint boundaries

The dashboard reads the account aggregate and recent rows from GET /api/citizen/dashboard, draft pages from GET /api/citizen/grievances, and citizen notifications from GET /api/notifications. Residence comes from the signed-in account. The separate incident selector supplies the backend district, subdistrict and locality codes. With no verified district the backend can hold the confirmed report for human review.

The Category Master comes from GET /api/categories. Advisory text uses POST /api/intake/draft and /api/intake/clarify and voice uses POST /api/voice/transcribe after consent. The manual form remains available without either service. The creation schema has no manual urgency field. Advisory urgency stays visible as advice. The preview does not link a graph thread to a report that the citizen may edit.

POST /api/grievances creates an account-owned draft. PATCH updates an editable owned draft. Optional private evidence attaches to that draft via the existing private upload endpoint. Only a separate, explicitly consented POST /api/grievances/{id}/confirm advances it. The receipt requires the returned account-owned record to have a confirmed timestamp. Tracking references in URLs contain no credential. Legacy anonymous tracking retains its private header-based tracking code.

Saathi uses the verified consent-text, grant, status, revoke, and assisted-draft endpoints. The helper does not see a confirmation action. The owner can reopen the linked server draft after inspecting a known consent. Routine local IndexedDB drafts are scoped to the current account and remain separate from server submissions.

Nationwide reference coverage requires the approved frozen V2 snapshot. A local ASR model is required for actual transcription. Full case history, notification management, profile editing, extended Setu offline behavior, and post-submission tracking and ProofLock enhancements remain follow-on work. Backend response-level minimization from the Auditor phase remains a backend dependency.

## Preview verification

Run TypeScript with npm.cmd run typecheck from the preview source. The isolated production copy was built with npm.cmd run build and generated 19 static pages. Set NEXT_PUBLIC_NIVARAN_API_BASE to http://127.0.0.1:8124 for the production build. Start the isolated backend using frontend/e2e/officer-v4/serve_fixture.py and serve the production copy at http://127.0.0.1:3000. From the preview source set PHASE1_FIXTURE to the printed browser-input path and E2E_BASE_URL to http://127.0.0.1:3000, then run playwright test e2e/citizen-preview.spec.ts --project chromium.

All three Chromium tests passed in 23.5 seconds. They covered the public pages and real sign-in, role rejection, dashboard, separate residential and incident identifiers, advisory analysis and clarification, manual editing, one confirmed submission and its account-owned receipt, language switching and responsive layouts, and assisted owner confirmation. The browser recorded synthetic microphone audio and exercised the transcription request failure and manual fallback. Successful local ASR inference was outside this fixture run.
