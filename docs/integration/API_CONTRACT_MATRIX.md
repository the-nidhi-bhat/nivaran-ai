# Integration contract and validation

FastAPI entrypoint `backend/app/main.py:create_app` constructs the ASGI app. SQLite schema version 2 is initialized and migrated on application lifespan. Set an absolute NIVARAN_DB_PATH to share storage between processes with different working directories.

| Interface | Caller and evidence |
|---|---|
| POST /api/grievances | Creates a server draft and private tracking token. |
| POST /api/grievances/{gid}/confirm | Body carries citizen_token. Verified assignment, work-order read-back from a second adapter, and 409 on repeat. |
| GET /api/grievances/{gid} | X-Citizen-Token. Adapter checks tracked status against the confirmation response. |
| POST /api/grievances/{gid}/feedback | Citizen token, fixed boolean, note. Negative feedback returned REOPENED. |
| GET /api/officer/queue | Officer key. Read back a persisted work order after adapter shutdown. |
| POST /api/incident-groups and /api/incident-members | Officer key. Missing group credential returned 403. Two individual IDs survived a repeated member addition and were read back through GET /api/incident-groups/{incident_id}. |
| POST /api/notifications | Officer key. Same local SLA notification twice produced two rows. Automatic retries are unsafe. |
| POST /api/agent/run | Action and payload envelope. Authorized clear_dispute returned 500 before and after a dispute, including on retry. No human-review approval action found in dispatch. |
| GET /api/officer/case-memory/{gid} | Officer key. Backend currently serves lexical results. The graph separately uses app.retrieval.query.search. |

All registered routes from the merged source follow. A route listing alone establishes no runtime result.

- `GET /`
- `GET /health`
- `GET /api/categories`
- `GET /api/departments`
- `POST /api/grievances`
- `POST /api/grievances/{gid}/confirm`
- `GET /api/grievances/{gid}`
- `POST /api/grievances/{gid}/feedback`
- `GET /api/officer/queue`
- `POST /api/officer/work-orders/{order_id}/complete`
- `GET /api/officer/audit`
- `GET /api/officer/insights`
- `POST /api/agent/run`
- `GET /api/officer/case-memory/{gid}`
- `POST /api/incident-groups`
- `GET /api/incident-groups/{incident_id}`
- `POST /api/incident-members`
- `POST /api/notifications`
- `GET /api/notifications`
- `GET /api/incident-members/{incident_id}`

## 2026-12-02 integration rerun (temporary SQLite, Python 3.11)

| Check | Observed evidence |
|---|---|
| Normal flow | Draft -> token confirm -> `ASSIGNED` -> persisted work order; second confirm 409. |
| Protected flow (`C010`) | Confirm -> `HUMAN_REVIEW`; no work order; no `AUTO_CLOSE`; incident candidates exclude it. |
| SLA privacy defect | The same protected case appears in `GET /api/officer/insights.sla_alerts` (backend issue B6). |
| Dispute | Negative feedback -> `REOPENED` and note persists; direct closure during dispute -> `HUMAN_REVIEW`; agent `submit_feedback` closes the same case (`CLOSED`, `auto_closed=True`) — backend issue B3. |
| Dispute clearance | `clear_dispute` -> 500 before and after a dispute (7 columns / 6 placeholders; B1). |
| Human-review approval | No action/route exists to move `HUMAN_REVIEW -> ASSIGNED` (B5). |
| Incident grouping | Group creation and repeated membership preserve separate IDs; no case deletion. |
| SLA deadline | `due_at - confirmed_at == sla_days * 86400` (3 days for the synthetic category). |
| Notification retry | Same notification twice -> two outbox rows; retry is not idempotent (B7). |
| Retrieval | E5 semantic scores differ from lexical fallback; both label their mode and return real IDs, no raw complaint text. |
| Trace | Local sanitized JSON export verifies; token-like `thread_id` redacted; no public endpoint/link created. |
| Voice | `faster-whisper:small` real ASR (`real_call=True`, `status=OK`, `detected_language=en`); no HTTP/UI wiring, so the frontend remains an honest local-preview recorder. |
