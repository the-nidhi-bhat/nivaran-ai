# Verification log

All evidence below is from the synthetic Windows workspace. Browser runs used local FastAPI and Next.js. Windows Brave is the executable used by the demo, navigation, section, route, directory, gallery, national reference and expanded control scripts. Playwright Chromium ran the general acceptance tests, interaction checks and synthetic speech harness.

## Candidate checks

| Command or exercise | Observed result |
|---|---|
| Production browser acceptance run `run-20261216-183555-57486447` | Eight groups exited 0. Chromium passed 20/20 including lifecycle 2, account and geography 5, citizen phase two 3, citizen preview 4, regional 2, auditor 2 and accessibility 2. No serious or critical axe findings in tested scopes. Standalone officer production regression passed at 320, 390, 768 and 1672 px including metrics and authorization. |
| `node e2e/preferences-review.cjs` | Guest and all four dashboards passed Easy Mode toggling, three languages, heading after refresh and 50 visible Tab stops across five surfaces. |
| `npm run typecheck` and `npm run build` in isolated production copy | Both passed. Next.js generated 24 static pages. The route inventory counts 21 product pages. |
| `node e2e/control-inventory.cjs` | 527 entries including API references. IDs are retained across obsolete component removal. |
| `node e2e/review-local.cjs` | All four role launches returned 200. Refresh, other-role denial, independent tab rejection, logout, unauthorized reuse and simulated client expiry passed. Expiry uses an expired client timestamp. |
| Availability POST to `/api/local-review` with matching loopback origin and host | Production 3100 returned 404. Development 3320 returned 204. |
| `python -m unittest scripts.test_local_review` | 4 passed. |
| `python -m pytest backend/tests/test_integration_m1_m8.py -k voice -q` | 6 passed, 12 deselected, 2 warnings. |
| `node e2e/speech-review.cjs` with synthetic English, Hindi and Marathi WAVs | Real local inference. Browser permission denial, cancel, editable text, preview, clear and transfer passed. Network failure on retry preserved the edited English transcript. See [sample errors](speech.md). |
| `node e2e/final-review.cjs` | 21 routes × three languages × three widths. All 189 checks returned no overflow, empty or non-Devanagari localized title findings. The final run reported no HTTP or browser errors. |
| `node e2e/section-review.cjs` | 39 staff sections selected by Enter in 14 regional, 11 auditor and 14 officer sections. 117 localized captures with zero document overflow. The collapsed navigation height check passed. |
| `node e2e/boundary-review.cjs` | Home and four dashboards at 320 and 1920 pixels. Officer menus tested with Escape, focus return and pointer interaction. |
| `node e2e/gallery-review.cjs` | Landing, sign-in and sign-up galleries passed autoplay, pause, keyboard selection, arrow wrap, swipe and resume. 30 slide images inspected. |
| `node e2e/national-review.cjs` | Selected Andhra Pradesh, Goa and Chandigarh. Synthetic registration returned 201. Incident location and language persistence passed without submission. |
| `node e2e/interaction-review.cjs` and `node e2e/navigation-review.cjs` | Menu, focus, motion preference, loading, location, unmatched search recovery, public links, role links and username-only autofill passed. |
| `node e2e/directory-review.cjs` | Nine external navigations with opener and referrer checks. Two external destinations denied access. |

## Reproduction and scope

The complete run used an isolated copy of the frontend with a junction to its installed dependencies and the repository's `scripts/run_v4_acceptance.ps1` workflow adapted to the copy. A disposable fixture was recreated per test group. This kept the development server on 3320 hot while production ran on 3100. Browser receipts are local. No signed sessions or private fixture inputs should be added to source control.

To repeat the individual control probes, use a disposable frontend copy under `reports/acceptance-run/<run>/frontend`, copy the current `docs/PORTAL_CONTROLS.tsv` alongside it under `<run>/docs`, then run `node e2e/control-inventory.cjs --instrument` in that copy before building. The standard production build must omit instrumentation. Set the fixture API base to loopback 8124. Start the isolated production app on 3100 and the ordinary officer fixture. From the main frontend folder set `PHASE1_FIXTURE` to the temporary browser-input path emitted by the fixture. Use `node e2e/control-probe.cjs` with guest, citizen, admin, auditor, officer, failure, deep, officer-deep, more or conditional. Use `SWEEP=1` for the inventory sweep of role pages. These are diagnostic probes. Read each assertion result, including CHECK lines, rather than counting a script exit as a pass. Retain rate limiting between runs.

The extra cases use `frontend/e2e/officer-v4/serve_fixture.py --expanded-controls` and `node e2e/conditional-review.cjs <fixture-path>` against an uninstrumented build. The synthetic subordinate administrator is restricted to S001. No delegation changes were submitted through the controls. The extra fixture includes overdue cases for pagination, a pair of synthetic pipe reports for the approval workflow and no real accounts. Use `--skip-grouping` for checks without model weights and `--grouping-only` with cached E5 enabled for the focused test.

## Earlier failures retained

The first production attempt had a metadata click timeout, a policy certificate wait timeout and an unstable lazy image locator. The follow-up added explicit waits, actual image decoding and responsive source checks. Early extra tests selected the wrong anonymous account destination, raced automatic geography recovery and used labels that included select options. The corrected controls target the visible roles. A full route sweep observed a 401 on an outstanding read after successful regional logout. The final sweep waits for the dashboard's dependent reads before logging out. Denial after revocation remains required.

The expanded setup first rejected a same-scope subordinate administrator with 403. The corrected fixture supplies a narrower jurisdiction. The first expanded run had only 2421 MiB available after the build and left local E5 disabled. Its grouping timeout is excluded from successful control counts.


The first standalone grouping run stopped at the runner's free memory check. The next started with 2383 MiB free and timed out waiting for the semantic mode. The focused fixture then isolated two cases with validated locality and added visible retry diagnostics. The hot reload server and API on ports 3320 and 8320 both returned 200.

The isolated Brave run of `node e2e/conditional-review.cjs <fixture> --grouping-only` started with 2129 MiB free. The initial loading state resolved with MULTILINGUAL_E5_REVIEW_CANDIDATES using cached weights offline. UI-348 retained the explanation, UI-347 approved the group and UI-350 reopened the original incident after a different lookup. See closure28/grouping3.log. These checks used synthetic records and real server responses.
