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
