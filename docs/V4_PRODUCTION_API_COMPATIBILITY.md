# V4 Production API Compatibility

## Verified source identity

- Production frontend branch: `feat/v4-arati-public-citizen`
- Remote frontend tip: `a07e68a8ed581e971311105ad7936720e38ae1b0`
- Officer/design-system tip: `aa7387fe5e1da5bcff0cf8d6880c37b174b26635`
- Admin/auth/auditor tip: `c62cfe52dd6d33384f11a020fb4052c7d981cea2`
- Integrated branch: `integration/nivaran-v4-production`
- Backend source branch: `integration/nivaran-v4-final`
- Backend source tip: `18e12eb04f7c752e1445853bdfd085f3e5fafd80`

The officer and admin/auditor branches are ancestors of the consolidated public frontend branch. No contributor backend snapshot was merged; frontend files and handover documents only were imported onto the latest consolidated backend.

## Integrated validation

- Frontend dependency lock: `npm ci` passed.
- TypeScript: `npm run typecheck` passed.
- Production build: `npm run build` passed; 23 static pages generated.
- Backend health: `GET /127.0.0.1:8000/health` passed using the isolated synthetic database.
- Geographic asset: SHA-256 matched `c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`.
- Browser smoke: `/`, `/citizen`, `/login`, `/officer`, `/admin`, `/auditor` returned HTTP 200.
- Four-role login: Citizen, Officer, Regional Administrator and Auditor each reached their role-specific destination.

## Compatibility matrix

| Role | Frontend capability | Backend contract | Status |
|---|---|---|---|
| Citizen | Registration, login, dashboard, grievances, tracking, ProofLock, Setu, profile, notifications | `/api/auth/*`, `/api/citizen/*`, `/api/grievances/*`, `/api/setu/*`, `/api/notifications` | Compatible |
| Officer | Command dashboard, queue, workbench, work orders, certificates, memory, incidents, SLA, trust trail | `/api/officer/*`, incident and trust routes | Compatible |
| Regional admin | Governance, staff, departments, categories, policy, incidents, SLA, analytics, audit | `/api/admin/*`, `/api/auth/staff/*`, related officer routes | Compatible |
| Auditor | Read-only dashboard, audit explorer, certificates, evidence, human review, system health | `/api/auditor/*`, `/api/trust/*`, `/api/private-evidence/*` | Compatible |

## Required adapter or security notes

- Clients must use `NEXT_PUBLIC_NIVARAN_API_BASE=http://127.0.0.1:8000` for this local integration.
- Operational staff routes use bearer sessions; the shared demo-key implementation is not an authorization mechanism.
- Citizen tracking secrets must remain in headers/bodies and must not appear in URLs or logs.
- Protected complaint descriptions and locality fields remain server-redacted.
- The frontend must continue to distinguish `CLOSED` from independently verified resolution.
- Live SMS, WhatsApp, email, Langfuse and public trace delivery remain explicitly unavailable.

## Deferred or external items

- Genuine live E5/hybrid benchmark remains below the 4 GiB RAM gate.
- Human EN/HI/MR voice WER/CER remains blocked by absent consented recordings.
- Public Langfuse/Judge trace remains blocked by missing authorized credentials.
- Independent Phase B sealed evaluation remains external.
- No real government integration or real citizen data is used.
