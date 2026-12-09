# V4 Final Integrated Status

> Historical integration snapshot. The candidate SHAs and test results below
> predate the PR #7 merge and the later acceptance run; consult the current
> [test report](TEST_REPORT.md), [README](../README.md), and
> [demo evidence](demo-evidence/) for current status and tracked screenshots.

**Verdict: CONDITIONAL GO - controlled local frontend/backend demonstration**

## Integrated candidate

- Backend branch: `integration/nivaran-v4-final`
- Backend HEAD: `18e12eb04f7c752e144585a` (full SHA: `18e12eb04f7c752e1445853bdfd085f3e5fafd80`)
- Production frontend branch: `feat/v4-arati-public-citizen`
- Production frontend SHA: `a07e68a8ed581e971311105ad7936720e38ae1b0`
- Integration branch: `integration/nivaran-v4-production`

The actual latest production frontend was imported without importing its older backend snapshot.

## Verified commands

1. Security and authorization regression: 58 passed.
2. Frontend `npm ci`: passed, with two existing Next.js/PostCSS dependency findings.
3. Frontend `npm run typecheck`: passed.
4. Frontend `npm run build`: passed, 23 static pages.
5. Backend `/health`: passed.
6. Integrated browser route smoke: 6/6 returned HTTP 200.
7. Four-role login: 4/4 role redirects passed.

## Expanded integrated verification

- Privacy, geography and private evidence: 66 passed.
- Citizen, ProofLock, officer lifecycle and innovation: 39 passed.
- Setu, Saathi, Trust Trail and research: 5 passed.
- Frontend npm audit: 0 vulnerabilities.
- Python dependency audit: no known vulnerabilities.
- Live four-role browser login: Citizen, Officer, Regional Administrator and Auditor passed.
- Complete backend suite with `NIVARAN_USE_E5=0`: 327 passed, 3 skipped, 1 failed.
- The sole failure is `test_repeated_index_loading_uses_cache`, which requires live E5 and was invoked with E5 disabled. It is not an enabled-workflow failure.
- Available RAM remained below the 4 GiB heavy-inference gate. Live E5/hybrid, Qwen and Whisper inference were not started.

## External pre-submission blockers

- Live E5/hybrid retrieval and semantic grouping need a separate resource window with at least 4 GiB available RAM.
- Genuine human multilingual voice accuracy requires consented recordings and remains unmeasured.
- Public Langfuse or signed-out observability remains blocked by missing authorized credentials.
- Independent sealed Phase B evaluation remains externally gated.

## Working flows

- Citizen dashboard and role routing.
- Officer command center and role routing.
- Regional administrator dashboard and role routing.
- Auditor read-only dashboard and role routing.
- Public homepage and citizen portal.
- Backend health and geographic service configuration.
- Existing server-side authentication, authorization and protected-response implementations.

## Screenshots

The screenshots from this historical run were in the ignored
`frontend/test-results/integrated/` directory and are not included in this
checkout. Current tracked screenshots are listed in the [README](../README.md).

- `home.png`
- `citizen.png`
- `login.png`
- `officer.png`
- `admin.png`
- `auditor.png`
- Four-role authenticated portal screenshots.

## Limitations

- Live Qwen/E5/Whisper heavy-inference windows were not started below or without a confirmed 4 GiB resource gate.
- Human voice accuracy and public observability remain external blockers.
- The integrated demo uses isolated synthetic data and account credentials.
- No real email, SMS, WhatsApp or government integration was triggered.
