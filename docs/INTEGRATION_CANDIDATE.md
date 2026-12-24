# Full-stack integration candidate

## Run the demonstration

For a clean installation follow [the README](../README.md) and use the checked-in synthetic geography builder. Keep the SQLite file private. Before upgrading an existing database, stop writes and take a restorable backup. The app initializes its schema on startup. This candidate adds no migration or new provider key. See [configuration](../.env.example) and [API contract](API_CONTRACT.md).

On the prepared Windows machine, use [Explore Demo](http://127.0.0.1:3320/portals). To restart an inactive review environment use `powershell -NoProfile -File scripts/Start-LocalReview.ps1 -National -LocalDemo` from the project root. This requires the approved local geography handoff, existing synthetic database and current user's provisioned Windows vault. The Next development server on 3320 and API on 8320 are loopback-only. Never forward them. A clean install uses ordinary registration and sign-in. [Local access safeguards](FOUR_ROLE_DEMO.md) apply.

| Role | Demonstration | Boundaries |
|---|---|---|
| Citizen | Sign in, report a leaking pipe at a fictional bus stop in the seeded area, inspect the draft and confirm. Retain the receipt ID. | A local Setu record or unconfirmed draft is not a filing. Saathi requires consent. |
| Officer | Locate that ID in the assigned queue, inspect routing, record the repair and supply the required evidence. | A completion claim awaits citizen verification. |
| Citizen | Report that the leak continues. Verify reopening and refresh. | A dispute prevents automatic closure. |
| Regional administrator | Find the same ID in scoped oversight. Review the dispute and authorize justified corrective work. | Region and assignment limits apply. |
| Officer and citizen | Complete the corrective order. Confirm the fix only after checking the new claim. | Sensitive cases require authorized human review. |
| Auditor | Find the receipt in Audit Explorer and check the chain and recorded reasons. | Read-only, with protected content withheld. |

Use fictional details and a consenting synthetic test identity. Keep national place selection separate from the limited staff assignments. No official records, external dispatch or real agency delivery are demonstrated.

## Integration and release notes

The browser uses the existing FastAPI contract and SQLite persistence. No API paths, schema or role grants changed. Staff reads mask sensitive-only descriptions even with delegated review. Shared incidents mask protected member text and location, including historical records. Protected group rationales are withheld. The operational portal continues to reject incident access outside ordinary read scope.

The portal directory separates sign-in from development-only demo launch. Navigation follows the selected section, and Easy Mode has a visible switch. Hindi and Marathi dictionaries now include 90 service catalogue labels. Names, account identifiers and product names can retain their original spelling. Unknown catalogue values retain the supplied label. Edited voice text can be cleared and retyped. Review place names, dates and negation against the recording. No prompt-based text completion was adopted because trials inserted words absent from the audio.

## Source reconciliation

The isolated branch starts at `1c03592`, descended from `bd6e73d` and fetched main `cddf55f`. Develop `e72e85f` is also in the history. See [contributor evidence](CONTRIBUTOR_INTEGRATION_MATRIX.md). Preserve the parallel public citizen source at `aacf9ed` and the separate Vite QA prototype. The running product uses the integrated Next.js implementation. The alternative safety branches are not wholesale merges. The existing sufficiency policy and multilingual review holds remain authoritative. The added matrix adapts tests from `4eae3f0` to the existing generic protection marker and stricter incident access denial. A reviewer does not gain access merely through a review delegation.

## Verification

Run `npm run lint`, `npm run typecheck`, `node e2e/check-locales.cjs` and `npm run build` in frontend. Lint currently invokes TypeScript. From the root use `pwsh -NoProfile -File scripts/run_v4_acceptance.ps1` with free ports 3100 and 8124 and an isolated build directory. The local run used the same suite with the frontend path redirected to a disposable copy to preserve hot reload. Run `python -m pytest backend/tests -q` with the CI geography fixture, provider none and optional online services off. [Browser and speech evidence](../reports/product-completion/closure/REVIEW.md) covers the historical candidate. Independent evaluation and release approval remain separate.

### Frontend follow-up

The 19 December integration review carries forward the three-language Brave sweep of 21 routes and 39 sections. Both language audits included visible text, placeholders, titles, alt text and ARIA labels. The targeted rerun covered all staff sections after catalogue localization. The last officer profile label and raw incident analysis status were corrected after that sweep and all 14 officer sections passed the follow-up run. The dictionary check covers 605 distinct literal calls counted by area, including conditional messages. Dynamic data, proper names and the full cross-product of API error states are outside that count. Public navigation passed 18 destination and active-link checks with Easy Mode switched on and off at 1440, 390 and 320 pixels.

The updated formal count is 68 of 69. C3 remains open. Synthetic Chromium speech using the cached small model still had 0/16 English, 11/19 Hindi and 16/12 Marathi word edits. Do not infer human speech quality from synthetic voices. The updated recording flow supports speech hints, editable Devanagari text, cancellation and manual recovery. A physical microphone check is still required. Independent evaluation is separate.

### Integration checks on Windows

| Command or suite | Evidence |
|---|---|
| Frontend lint, typecheck and production build | Passed. Next generated 24 static pages. |
| Production browser groups | Lifecycle 2, account and geography 5, citizen phase two 3, citizen preview 4, regional 2, auditor 2. The initial accessibility run passed one and failed one before scanning the dashboards due to an obsolete card selector. The replacement targets the four role links and both accessibility tests passed on the rebuilt application. Total 20 distinct tests passed across runs. |
| Standalone officer test | Passed at 320, 390, 768 and 1672 pixels. |
| Original privacy branch matrix | 12 passed and 3 failed. A real sensitive-only description leak was corrected. The stricter incident denial and existing generic non-review mask remain. |
| `python -m pytest backend/tests/test_staff_privacy_matrix.py -q` | 15 passed. Review-context text is also masked, a stricter rule than the parallel branch. |
| `python -m pytest backend/tests/test_geography.py -q` | Default 19 passed and 5 skipped. Authorized nationwide asset 23 passed and 1 skipped. The miniature CI geography database must not be used as a nationwide fixture. Run geography separately from the remaining backend tests as in CI. |
| `node e2e/public-navigation.cjs` and `node e2e/section-review.cjs` | Brave header, Easy Mode and officer follow-up ran on the prepared synthetic instance. Use `OFFICER_ONLY=1` for the targeted section run. |
