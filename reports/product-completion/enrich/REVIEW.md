# Windows owner review, 16 December 2026

## Scope and reproduction

The starting candidate was 6d7594bfd1d0d691d3108739e2984bb15970bf46 on codex/portal-acceptance. The recovery repository under reports/acceptance-run/ux-candidate holds the implementation commits. The original checkout stays at bd6e73d3a7688c1b68fe4ca5bb0f24de33d36267 with work in place. No merge, push, backend edit or independent approval occurred.

See docs/FOUR_ROLE_DEMO.md for startup and private demo access. The primary Windows development site uses port 3320 and FastAPI on 8320. Brave displayed the NIVARAN document, grievance action and public service directory at the expected address. The local launcher could not start a second listener while these ports were occupied. Both existing endpoints answered successfully. The 3321 and 8321 preview is a separate temporary process for reference data. Do not use the national reference snapshot as evidence of nationwide operational routing.

## Defects and observations

Paths in this table are relative to reports/product-completion/enrich. Original screenshots and temporary loading states have separate names. A missing before image is identified below. Do not distribute raw fixture directories or credential vaults.

| Page | Observed issue and cause | Correction | Evidence and result |
| --- | --- | --- | --- |
| Citizen entry | A signed-out deep link rendered only an inline gate without a page title or onboarding path. No backend outage was reproduced. | A localized entry screen explains filing and offers sign-in, registration and help. Returns use a citizen route allowlist. | before-guest.png, gate1280.png, gate390.png, settled-guest.png. Session check, login, API reads and logout in settled2.log. |
| Filing | The header toggle and two form buttons controlled the same setting. | One header control switches modes. | before-hi.png and key-entry.png. key.log confirms retained edits, reauthentication and logout. key-expired.png shows the gate after revocation. |
| Citizen dashboard | The pending section offered verification even with no work awaiting confirmation. | Show local drafts in that state and verification for eligible work. | citizen-en-1440.png and tablet/citizen-dashboard.png. |
| Setu | No main heading stopped the route review. The editor used the page name as its card title. | Add a main heading, localized synchronization guidance and a specific editor label. | detail-citizen-setu.png and tablet/citizen-setu.png. |
| Citizen records | English fallback text appeared beneath Marathi titles. | Add Hindi and Marathi guidance for ownership, acknowledgements, drafts and read state. | Initial tablet images were replaced on the repeat pass. See tablet/citizen-grievances.png and tablet/citizen-notifications.png. |
| Officer | Five requests returned 401 in the first staff sweep. The precise timing was unresolved. | Stop protected reads during logout and avoid an immediate duplicate navigation in the sweep. Localize upload labels. | staff.log and sweep-combined.log. No HTTP errors in the repeat sweep. No before image for this network symptom. |
| Regional and auditor | Large metric grids used repeated card styles for related numbers. | Group label and count pairs in compact rows with distinct regional and audit colours. | regional_admin-en-1440.png, auditor-en-1440.png and tablet equivalents. No new before images. |
| Sign-in and registration | Initial screenshots could precede the client session and demo check. React reported hydration differences during early scans. | Wait for the demo controls before running axe and capturing the active form. No hydration warnings were suppressed. | civic4.log, civic5.log and loaded-login.png. Timing remains worth monitoring. |
| Portal access | Discovering passwords required a shell. | Local Windows helper reveals only a selected account while pressed. No automatic authentication or production login changes. | loaded-portals.png, loaded-register.png, demo.log and retry.log. The private helper was checked without capturing any secret. |
| Learning Centre | No structured external resource directory. | Nine locally illustrated, contextual links, with external indicators and isolated tabs. | resources1280.png, resources390.png, links.log and extra.log. No new before image. |

## Evidence limits

Review used reduced contact sheets for layout comparisons, individual captures and browser DOM checks. Tall reduced images establish layout only. They cannot prove fine typography, translations or every possible branch of an interaction. The route sweep checks document and heading width, title presence and Devanagari text in translated main headings. It records first Tab focus and network responses. A separate keyboard exercise checks focus visibility, entry and expiry. The raw control inventory includes source references and dynamic prefixes. One row does not necessarily mean one unique rendered control.

The first production acceptance run, run-20261216-034724-7e0c85a7, had 17 passes and one regional test failure. The request to sign in a newly provisioned synthetic staff member received ECONNRESET. Moving that request to Playwright's separate request fixture preserved the response and authorization assertions. No application permissions changed. First-run results are excluded from the rerun count. On the live site one citizen logout check timed out waiting for navigation, then passed with a longer navigation allowance. The staff route test initially expected logout inside the provisioning form. It now waits for the provisioning form and uses the administrator portal to log out.

The national API check enumerated 28 states, 8 Union Territories and 790 districts and sampled child records. The browser selected localities under Andhra Pradesh, Goa and Chandigarh. A real microphone, speech recognition accuracy, independent translation review and complete manual verification of dynamic controls remain outside the verified evidence.

## Results and recovery

The second production run (run-20261216-041202-49410655) passed 19 Playwright tests, zero failed and zero skipped, plus the separate officer check. The authenticated axe output lists zero violations on each of the four dashboards. After the last Setu, citizen copy and officer changes, TypeScript and a fresh production build passed. Run run-20261216-042841-1b26bf31 repeated the three citizen operations tests and the separate officer check successfully. The 19-test run predates those last edits. No backend regression was requested by a code change.

The route sweep found no HTTP or page errors and no heading or page width overflows in 189 combinations. The 368 inspected PNG paths include repeated runs and loading states, with 129 in the live review folder, 99 in the first run, 113 in the second and 27 in the targeted run. See evidence.json for relative paths. The screenshots stay on the review laptop. Only the index and selected non-secret results accompany this review in the candidate bundle.

The 69-row matrix records 61 verified, 3 partial and 5 unverified. The remaining items are C3 and G1 through G5, G10 and G12. Verification of rendered Devanagari titles does not establish full translation accuracy. No public staff registration, automatic privileged sign-in or external support submission service was added.
