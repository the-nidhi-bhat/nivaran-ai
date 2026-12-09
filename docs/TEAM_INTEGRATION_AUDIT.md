# TEAM_INTEGRATION_AUDIT

> **Historical snapshot:** this read-only audit describes the integration
> workspace and branch refs as of 2026-12-04. It is not the current `main`
> status or release checklist. Use the
> [contributor integration matrix](CONTRIBUTOR_INTEGRATION_MATRIX.md) and
> [test report](TEST_REPORT.md) for current repository evidence.

Date: 2026-12-04 (read-only audit, no application code changed)
Branch audited: `integration/ai-backend-final` @ `3ad24eb8fa29751e8c8e0a975635a591df9285ba`
Worktrees: `C:/Users/theni/OneDrive/Desktop/projects main/nivaran-ai` (`feature/m3-langgraph-orchestration` @ `cee4244`), `C:/Users/theni/OneDrive/Desktop/projects main/nivaran-ai-integration` (`integration/ai-backend-final` @ `3ad24eb`).
Remote: `origin https://github.com/the-nidhi-bhat/nivaran-ai.git` (fetched read-only; no pull/merge/rebase/reset/clean/force-push).

## Evidence method
- `git fetch --all` (safe, refs refreshed). `git ls-remote --heads/--refs/pull/*/head` inspected.
- Ancestry: `git merge-base --is-ancestor <teammate-tip> integration/ai-backend-final` = YES for all named teammate branches.
- File-level: `git diff --name-only integration.. <teammate-tip>` reviewed (differences are integration-forward changes; teammate tips are ancestors).
- Commit/file ownership inspected via `git show --name-only` for each teammate tip/known commits.
- No Sai/Sai-named author/branch/ref found (`git shortlog -sne --all`; branch/ref scan).

## PR/branch reference verification
| Reference (user-provided) | Actual verified ref |
|---|---|
| Arati PR #5, `feature/arati-frontend-portal`, 6109ddb | `origin/feature/arati-frontend-portal` tip `4403456` (PR #5 head = 4403456). 6109ddb not found; 4403456 is newer tip. |
| Samruddhi PR #6, `feature/backend-core`, 8fb254e | `origin/feature/backend-core` tip `b0111a0` (PR #6 head = b0111a0). 8fb254e exists in branch history. |
| Shreya `feature/accessibility-i18n` | `origin/feature/accessibility-i18n` tip `c545a8e`. |
| Sai | No identifiable branch/author/PR/ref in local+origin evidence. |

## Teammate coverage

| Teammate | Branch | Latest commit | Contribution (actual files/commits) | Included in integration? | Missing | Conflicts / regression risk | Recommended integration action |
|---|---|---|---|---|---|---|---|
| Arati (aratipatil9380-max) | `origin/feature/arati-frontend-portal` (PR #5) | `4403456` fix(frontend): improve accessibility, multilingual labels and offline reliability | 12 commits visible: unified civic portal/guided citizen reporting, officer command center, audit timeline/explainability, backend-core officer API integration, trust trail/human review/incident evidence, officer defect fixes, Playwright QA isolation, accessibility/multilingual labels/offline reliability. Key files: officer dashboard/components (`CaseQueue/CaseDetail/WorkOrders/AuditTimeline/TrustTrail/HumanReviewWorkbench/IncidentEvidenceCard/NotificationsPanel/CaseMemory/InsightsPanel/officer-copy`), citizen/tracking pages/components, `frontend/public/sw.js`, `frontend/lib/service-guides.ts`, `frontend/tests/*` (officer-e2e/functional, citizen-functional, accessibility-regressions, setu-offline, qa-fixtures). | YES. Ancestor of integration (merge-base = tip). Merge commits present (`13b459e`, `0dc3e45` merged origin/feature/arati-frontend-portal). Tip-touched files still exist (`sw.js`, `service-guides.ts`, accessibility/setu tests, IncidentEvidenceCard etc.). | No missing commit evidence. Integration has since modified many Arati frontend files (citizen/officer pages, components, api/lib/messages) for M1-M8/LLM/E2E; this is expected forward integration, not deletion. | Medium: integration diverged substantially from Arati tip (many frontend files changed). Any re-merge of old Arati branch would regress Session 1 fixes. Arati’s new frontend work should be based on current integration contracts, not old branch replay. | **Do not merge old Arati branch.** Preserve her original commits (already in history). For new Arati work, hand off current API/contracts and ask her to branch from/rebase onto latest integration; review diffs file-by-file. |
| Samruddhi (samrudhi gundappanavar) | `origin/feature/backend-core` (PR #6) | `b0111a0` feat: persist citizen feedback and harden schema migrations | Commits: backend APIs/authorization/security (`c0eb3b1`), regression tests (`b626bb1`), docs/handoff (`125fc06`), doc correction (`8fb254e`), DB migration hardening + citizen feedback persistence (`b0111a0`). Key files: `backend/app/main.py`, `backend/app/db.py`, `backend/schema.sql`, `backend/tests/test_database_foundation.py`, `backend/tests/test_database_reliability.py`, `backend/tests/test_security.py`, `backend/tests/test_retrieval.py`. | YES. Ancestor of integration (merge-base = tip). Her schema/db/main/tests files remain present and have been further extended by Session 1 (M1-M8, LLM, dispute/SLA). | No missing commit evidence. | Medium: Session 1 heavily evolved `main.py/db.py/schema.sql`; blind merge would regress. Security/DB hardening must be preserved during further refactors. | **Do not merge old branch.** Treat as integrated baseline. Any remaining Samruddhi items should be cherry-picked as small reviewed patches against current integration only if a concrete diff shows missing behavior. |
| Shreya (Shreya Rathod) | `origin/feature/accessibility-i18n` | `c545a8e` fix: complete multilingual citizen coverage | Commits: multilingual citizen accessibility (`fe20c7f`), stabilize multilingual citizen frontend (`6928f3a`), complete multilingual citizen coverage (`c545a8e`). Key files: `frontend/app/citizen/page.tsx`, `frontend/app/page.tsx`, `frontend/app/about/page.tsx`, `frontend/app/help/page.tsx`, `frontend/app/track/page.tsx`, `frontend/components/shared/SiteHeader.tsx`, `frontend/components/citizen/LanguageSwitcher.tsx`, `frontend/lib/i18n.ts`, `frontend/messages/{en,hi,mr}.json`. | YES. Ancestor of integration (merge-base = tip). Files exist; integration further modified citizen/messages/i18n for intake/LLM/E2E. | No missing commit evidence. | Medium: integration modified same multilingual files after Shreya tip. Future Shreya frontend changes should rebase on current integration. | **Do not merge old branch.** Preserve commits. Coordinate new i18n/accessibility work against current `citizen-copy.ts/messages/lib/i18n.ts` contracts. |
| Sai | Not found | Not found | No identifiable contribution in git authors/branches/remotes/PR refs. | N/A | Unknown - no repo evidence. | Low (audit gap, not code conflict). | Ask team for Sai’s exact branch/commit/PR or patch; audit before integrating. |
| Nidhi (Session 1 integration owner) | `integration/ai-backend-final` (+ feature branches) | `3ad24eb` | AI/backend/db/integration work: M1-M8 wiring, LangGraph, E5 retrieval, voice, SLA/dispute recovery, LLM adapter/grounding/GPU verification, observability, E2E, docs/tests. | N/A (current branch) | See blockers/inventory below. | — | Continue Session 1 backend/AI/integration ownership; hand off frontend contracts to Arati/Sai/Shreya. |

## Integration findings
- All named teammate remote tips are ancestors of `integration/ai-backend-final` (no unmerged teammate tip commits detected).
- PR heads match remote tips: PR#5=4403456, PR#6=b0111a0, PR#4=cee4244, PR#3=f5db99f, PR#2=fc70bca, PR#1=a0fc9ff.
- `git diff --name-only integration.. <teammate-tip>` lists many files because integration moved ahead; not evidence of missing teammate work.
- Integration has modified teammate-owned frontend/backend files after their tips (expected). Risk is regression during future refactors, not missing merges.
- No other local worktrees besides `nivaran-ai` (feature/m3-langgraph-orchestration) and `nivaran-ai-integration`.
- Untracked local scratch scripts in integration worktree (`audit_llm.py`, `check_*.py`, `test_import.py`, `verify_converse.py`, etc.) are not teammate contributions and should not be committed.

## Safe targeted integration strategy (if future teammate work appears)
1. `git fetch --all` only. Inventory new commits/files.
2. Compare by file/feature, not commit count. Check `git merge-base --is-ancestor`.
3. For missing behavior, cherry-pick smallest patch onto a throwaway review branch from `integration/ai-backend-final`; run targeted tests.
4. Never merge old long-lived feature branches wholesale into integration.
5. For frontend-owned modules (Arati/Sai/Shreya), prefer PRs rebased on latest integration with API contract checks.
6. For backend-owned modules (Session 1), Session 1 reviews/ports only required deltas.

## Product inventory (evidence-backed snapshot)

### Frontend routes/pages (current integration worktree)
- `/` home (`frontend/app/page.tsx`)
- `/citizen` citizen grievance flow (`frontend/app/citizen/page.tsx`)
- `/track` tracking (`frontend/app/track/page.tsx`)
- `/officer` officer command center (`frontend/app/officer/page.tsx`)
- `/setu` (`frontend/app/setu/page.tsx`)
- `/about`, `/help`, `/how-it-works` content pages
- Shared: `components/shared/{SiteHeader,ServiceGuide}.tsx`, citizen/officer components, `frontend/lib/*`, `frontend/messages/*`.

### Backend APIs (FastAPI routes in `backend/app/main.py`)
- Public/system: `GET /`, `GET /health`, `GET /api/categories`, `GET /api/departments`
- Citizen intake/voice: `POST /api/intake/draft`, `POST /api/intake/clarify`, `POST /api/voice/transcribe`
- Grievance lifecycle: `POST /api/grievances`, `POST /api/grievances/{gid}/confirm`, `GET /api/grievances/{gid}`, `POST /api/grievances/{gid}/feedback`
- Officer: `GET /api/officer/queue`, `POST /api/officer/work-orders/{order_id}/complete`, `POST /api/officer/grievances/{gid}/review`, `GET /api/officer/audit`, `GET /api/officer/insights`, `POST /api/officer/sla/scan`, `GET /api/officer/case-memory/{gid}`
- Agent/LLM: `POST /api/agent/converse`, `POST /api/agent/run`, `POST /api/agent/graph/run` (registered multiple times - duplicate registration risk; verify effective handler)
- Incidents/notifications: `POST/GET /api/incident-groups*`, `POST/DELETE /api/incident-members*`, `POST /api/incident-groups/approve`, `POST/GET /api/notifications`
- Note: officer/admin endpoints use demo admin key guard in places; full multi-user auth/jurisdiction not yet implemented.

### AI/backend modules
- `backend/app/llm/adapter.py` - provider-independent LLM adapter (local/openai_compatible/none), dynamic Category Master validation, grounding, timeout/busy fallback, sanitized trace hook.
- `backend/app/agents/langgraph_orchestration.py` - LangGraph intake/clarify/policy/confirmation graph; LLM advisory-only.
- `backend/app/intake/*` - deterministic intake/classify/extract/abstain/service.
- `backend/app/retrieval/*` - E5 semantic retrieval/index/embed/query + lexical fallback.
- `backend/app/voice/transcribe.py` - faster-whisper transcription path.
- `backend/app/policy.py` - deterministic Category Master policy.
- `backend/app/observability.py` - sanitized local JSONL trace (env-gated).
- `backend/app/insights.py` - insights/case memory/SLA helpers.

### Database
- SQLite `nivarandemo.sqlite3` schema v5 (observed tables): grievances, history_cases, categories, departments, work_orders, notifications, dispute_records, incident_groups, incident_members, audit_events etc. 800 synthetic history rows, 30 categories, 20 departments.
- Frozen geo snapshot v2 (Session 2, read-only, verified): `nivaran-ai-v4-preparation/data/handoff/nivaran_geographic_handoff_v2.db` SHA256 `c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`.

### Connected / tested / partial
- **Connected+tested:** citizen draft/confirm/track, officer WO completion, citizen dispute, corrective WO, final citizen-verified closure (Playwright 3/3 on isolated DB; DB audit evidence). Case memory semantic endpoint (API). LLM adapter unit tests (13) + dispute/SLA tests (8). GPU inference smoke on RTX 3050.
- **Partially tested / needs browser proof:** proactive SLA officer UI/notification browser flow, Case Memory officer UI browser flow, real GPU LLM-assisted citizen browser journey, clear-dispute/review browser-only path (E2E has conditional API fallback), LangSmith/public observability.
- **Not implemented / blocked:** genuine multi-user auth/jurisdiction, nationwide geo integration into app, full V4.0 workflows, admin governance, offline sync contracts complete productization, HI/MR real-speaker ASR verification, stronger multilingual model selection/benchmark, public LangSmith trace (credentials).

### Remaining HackFusion / V4.0 (high level)
- Mandatory 6 agentic capabilities demonstrated end-to-end in product; real GPU-LLM browser journey; proactive SLA officer-facing proof; case memory UI proof.
- Auth/accounts/roles/jurisdiction, geo search/PIN/validation in UI+API, admin workflows, full workflow V4.0, ProofLock 2.0 full integration, transfer-loop/repeat-failure escalation, offline sync account scope, research-war-room backend requirements, observability public evidence, independent evaluation readiness.

## Audit conclusion
No evidence of missing teammate commits for Arati/Samruddhi/Shreya named branches; all are ancestors of integration. Sai has no identifiable git evidence. Main risk is forward-integration regression/contract drift, not unmerged teammate tips. Preserve all teammate work; do not wholesale-merge old branches.
## 2026-12-04 - Workspace, port and publication reconciliation (GODMODE Directive 01)

### Workspace topology (verified)
Both "copies" are **git worktrees of one repository**, not separate repos:

| Path | Branch | HEAD |
|---|---|---|
| `nivaran-ai` | `feature/m3-langgraph-orchestration` | `cee4244` |
| `nivaran-ai-integration` | `integration/ai-backend-final` | `3ad24eb` |

`cee4244` is an ancestor of `integration/ai-backend-final`; the two worktrees are not divergent. Single remote: `https://github.com/the-nidhi-bhat/nivaran-ai.git` (private).

### Port to workspace mapping (measured from listening sockets and process command lines)
| URL | State | Serves | Backend |
|---|---|---|---|
| `localhost:3000` | running | `nivaran-ai-integration/frontend`, `next dev --port 3000` (PID 692) | `127.0.0.1:8000` |
| `127.0.0.1:3001` | **no listener** | nothing | n/a |
| `127.0.0.1:3100` | running | same worktree, `next start -p 3100` production build (PID 18696) | `127.0.0.1:8000` |
| `127.0.0.1:8000` | running | `nivaran-ai-integration/backend` uvicorn from `.venv-gpu` | temp E2E SQLite |
| `127.0.0.1:8002` | running | stray leftover QA backend | `%TEMP%\nivaran-qa-playwright.db` |

Both 3000 and 3100 serve commit `3ad24eb`. No Arati-only frontend is running anywhere. The reported "two different websites" are the **same build served by a dev server and a production server**; the observered transient `HTTP 500` on 3000 is explained by `frontend/.next` being shared between the long-running `next dev` (started 12/03) and the `next build` that ran 12/04 19:19.

### Frontend contribution comparison (`4403456` Arati -> `3ad24eb`)
24 files, +1690/-149, **zero deletions, one added file** (`frontend/e2e/lifecycle.spec.ts`). `globals.css` +6/-0, i18n bundles gained ~149 lines each with one deletion, only `TrustTrail` (29/29) and `playwright.config.ts` (14/34) were materially rewritten. Conclusion: the integration frontend **extends** Arati's portal rather than replacing it; her visual design is intact. No duplicate API layer or duplicated component exists.

### Contributor coverage (re-verified)
| Person | Reference | Ancestor of integration |
|---|---|---|
| Arati | `4403456` | yes |
| Samruddhi | `b0111a0` | yes |
| Shreya | `c545a8e` | yes |
| Sai | none | n/a - no commit, branch or author identity found in `git log --all` |

### Publication safety
- `.gitignore` blocks venvs, `__pycache__`, `*.sqlite3`, `.env*`, `node_modules`, `.next`, Playwright reports, logs. Gap found and fixed: `*.db` / `*.db-journal` were unignored.
- No tracked venv, `node_modules`, `.next`, model weights, `.env` (only `.env.example`) or geographic snapshot. Repo pack size 12.73 MiB.
- No secret patterns (`sk-`, `ghp_`, `AKIA`, private keys) in tracked text. Only placeholder/demo values.
- **Exposure found:** `reports/e2e/05-citizen-submitted.png` shows a plaintext citizen tracking token and grievance reference, introduced by `e41620f` and re-touched by `3ad24eb` - both inside the unpublished range. No tracked text file contains the token. The grievance still exists in the throwaway temp DB. The repository is private and the data is synthetic, but the token is real within the local demo.
- 76 commits would be published (`origin/main..integration/ai-backend-final`).
- `frontend/next-env.d.ts` is a Next.js-generated diff and should not be committed.

### Branch plan note
`feature/backend-v4`, `feature/frontend-officer-admin`, `feature/frontend-citizen` and `feature/frontend-accessibility` do not exist. `origin/feature/accessibility-i18n` (Shreya) and `origin/feature/arati-frontend-portal` (Arati) already cover overlapping purposes; creating new names instead of continuing those branches needs an explicit team decision.

### Publication decisions (approved 2026-12-04)
- **Token-in-screenshot:** accepted as a documented residual risk and published anyway. Rationale: the repository is private, the grievance is synthetic Nanded demo data, and the token is valid only against the disposable temp-DB E2E fixture, not the operational database. A redaction commit would not help, because the original blob remains reachable from `e41620f`; only a history rewrite would remove it, and history rewriting is prohibited by the directive. Prevention: `reports/e2e/*.png` is now gitignored so new captures stay local. Do not treat an E2E screenshot as safe to commit.
- **Backend change bundled with the baseline:** removal of the three unreachable `POST /api/agent/graph/run` duplicates (-123 lines, 32 registrations -> 29) plus the `*.db` / `*.db-journal` ignore gap.
- **`frontend/next-env.d.ts`** excluded: Next.js-generated drift, not a source change.
- **Branch structure:** the four role branches are created from the published integration commit; pre-existing teammate branches remain untouched.
