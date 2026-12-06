# NIVARAN V4 Officer Command Center

The workspace uses the [shared V4 design system](V4_DESIGN_SYSTEM.md).

## Officer data and integration

- The workspace reads the existing bearer session in `frontend/lib/auth.ts` and verifies it against `GET /api/auth/me` before mounting protected content. It uses `POST /api/auth/logout` for server revocation. The existing login page and role routing are shared with Samruddhi’s work.
- `GET /api/officer/dashboard` supplies authorized status counts and assigned jurisdiction. Department Directory and public geography lookups resolve labels from the authoritatively assigned codes. Geography lookup failure falls back to those codes.
- `GET /api/officer/insights` supplies SLA alerts using the server’s default clock. It excludes protected cases. The V4 geography snapshot is distributed separately.
- `GET /api/officer/queue` provides search, category/status filtering, newest-submitted order and pagination. Other sorting and supported operational views use the matching authorized pages. Assigned to Me uses active work-order ownership when visible. Pending Actions includes assigned, human review, reopened and partially resolved grievances. Disputed is the reopened grievance state. The queue has no update timestamp.
- In Progress counts assigned grievances with a visible, claimed, non-completed work order. Pending Work Orders counts authorized non-completed orders. Disputes and Corrective Actions counts reopened and partially resolved grievances awaiting follow-up. It does not count corrective action records already in execution.
- Case at a Glance loads `GET /api/officer/grievances/{grievance_id}/workbench` for completion evidence metadata. Protected queue rows withhold locality and the preview withholds protected evidence captions. The queue locality field uses the server’s broad incident label on visible routine cases.
- Existing officer tools remain available within the shell. Work Orders and ProofLock 2.0 share the existing work-order completion workflow. ProofLock closure remains subject to server policy and citizen verification.

## Banner photo

The officer banner uses a locally served copy of *Vidhana Soudha (Bengaluru) – Panoramic view* by iMahesh. The browser crops the photograph and applies a navy overlay. [Wikimedia Commons source](https://commons.wikimedia.org/wiki/File:Vidhana_Soudha_(Bengaluru)_-_Panoramic_view.jpg) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

The Reports menu opens the existing Trust Trail and audit view. Case at a Glance uses authorized workbench evidence metadata. The workbench does not return private image version references, so this view presents captions and evidence types when available.

## Focused production regression

From the repository root, run `python frontend/e2e/officer-v4/serve_fixture.py` in the backend virtual environment with the dependencies in `backend/requirements.txt` installed. This starts an isolated synthetic API on port 8124 and prints the path to a freshly generated browser fixture under the ignored `test-results/` directory.

In another terminal, set `NEXT_PUBLIC_NIVARAN_API_BASE=http://127.0.0.1:8124`, then build and start the frontend in production mode on port 3000. With Playwright Chromium installed, run `node frontend/e2e/officer-v4/check.cjs <browser-input.json path>` from the repository root. The script writes screenshots beside the generated fixture. Stop both servers after the run. The fixture credentials, databases, and screenshots are local test outputs.


## Officer operational workflow

- Case Workbench and Human Review use the selected case’s authorized queue row and workbench response. The jurisdiction shown is the signed-in staff scope. Protected descriptions, locality, staff identifiers and evidence captions stay withheld in these views.
- Policy Decision Certificate uses `GET /api/trust/cases/{gid}`. The local chain check, event outcome, and policy version come from the backend. Case department, staff jurisdiction and action availability describe current context. Free-text reasoning is shown only when a matching authorized timeline entry exists.
- Human Review posts approval, rejection or escalation to the existing review endpoint. For authorized dispute clearance it uses the existing `clear_dispute` action. Approval for a reopened case can create a corrective order. Clarification requests and direct classification correction have no supported officer mutation.
- Work Orders uses the workbench order, evidence and assignment history data. Claim, evidence metadata, completion assertions and corrective action use the existing write endpoints. Successful responses trigger a fresh case, queue and dashboard read. The current contract does not expose standalone progress notes or initial work instructions.
- ProofLock distinguishes completion assertions from citizen verification. A `CLOSED` status requires a matching current-order verification decision in the valid local ledger before the interface labels it citizen-verified. Protected cases can only request human closure through the server’s protected approval endpoint. Only citizens submit verification.
- Workbench evidence uses authorized metadata. The response does not list private image version references. Arbitrary external attachment URLs and image substitutes are excluded.


## Officer intelligence and accountability

- Case Memory reads `GET /api/officer/case-memory/{gid}` for an authorized routine case. The UI shows the server’s retrieval method, distinct dense/BM25/ranking scores, category, historical status and explanation. The response omits historical complaint text, resolution text, historical location fields and evidence attachments.
- RootCause Radar reads `GET /api/officer/insights` and shows server-proposed semantic groups only. Candidate approval uses the existing approve endpoint and is conditional on matching authorized category and locality, with server-side validation of exact geographic scope. There is no candidate rejection endpoint.
- Incident Evidence Card supports scoped lookup, manual creation, link, split, and open-incident status changes using the existing group/member endpoints. Resolving coordination requires every member to be closed. The reusable `IncidentEvidenceSummary` accepts an authorized record or candidate, with optional queue context for department and incident dates. Recorded incident responses do not preserve candidate similarity, a decision actor, or a separate decision timestamp.
- SLA Rescue shows server deadline calculations and heuristic risk explanations. Simulated results are read-only. Regional admins can persist real-time escalations; read-only SLA views correlate the exact alert key with authorized local notification state. Dashboard and queue continue using real-clock results.
- The read-only `AccountabilityTimeline` accepts an authorized `GET /api/trust/cases/{gid}` response and optional authorized workbench context. Protected free text is withheld by default. Available evidence records are displayed as metadata; retrieval, citizen response and verification are shown only when the backend recorded supporting events.
- Officer Notifications reads `GET /api/notifications`, then uses the officer acknowledgement endpoint for pending records. Type labels follow known backend event keys and unrecognized records stay generic. The API does not provide delivery receipts, custom message bodies, or notifications for every possible workflow transition.
