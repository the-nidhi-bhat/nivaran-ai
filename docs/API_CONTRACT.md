# Canonical API contract — `/api`, NOT `/api/v1`

**Read actual code in `backend/app/main.py` before editing.** This contract documents the local starter, not the eventual nationwide production APIs.

Backend base: `http://127.0.0.1:8000`; Next.js browser clients use `NEXT_PUBLIC_NIVARAN_API_BASE`. CORS allows local `:3000` development origins only by default.

| Method | Endpoint | Who | Behavior |
|---|---|---|---|
| GET | `/health` | Public local | Honest integration flags; `langgraph_connected=false`, etc. |
| GET | `/api/categories` | Public local | 30 policy categories, nonprivate fields |
| GET | `/api/departments` | Public local | 20 **synthetic** department records + source metadata |
| POST | `/api/grievances` | Citizen | Creates persisted SERVER DRAFT only; returns `grievance_id`, **private** `citizen_token` |
| POST | `/api/grievances/{id}/confirm` | Citizen/token | Confirms a draft; applies policy; creates mock assignment/work order if permitted |
| GET | `/api/grievances/{id}` | Citizen/token header | Returns case status and safe audit trail |
| POST | `/api/grievances/{id}/feedback` | Citizen/token | `fixed=true` requests policy-safe closure; `fixed=false` reopens |
| GET | `/api/officer/queue` | Demo admin header | Case queue + work order list |
| POST | `/api/officer/work-orders/{id}/complete` | Demo admin header | Saves officer completion **assertion**, citizen verification still required |
| GET | `/api/officer/audit` | Demo admin header | Local audit events |
| GET | `/api/officer/insights` | Demo admin header | Reviewable grouping candidates and due-date SLA alerts; optional `simulate_days_ahead` explicitly labeled |
| GET | `/api/officer/case-memory/{id}` | Demo admin header | Non-protected case's supporting lexical historical retrieval; not vector RAG |

## Request / response contract

Create draft:
```json
{"description":"The water supply pipe has been leaking for several days.","category_id":"C003","broad_location":"Bhokar"}
```
Response (IDs are randomly generated):
```json
{"grievance_id":"NIV-...","citizen_token":"SECRET_PRIVATE_TOKEN","status":"DRAFT","next_step":"Citizen confirmation required before routing."}
```
Confirm:
```json
{"citizen_token":"SECRET_PRIVATE_TOKEN"}
```
Citizen tracking uses `X-Citizen-Token` header; **do not put tokens in URL query parameters, logs or public screenshots**.

Feedback:
```json
{"citizen_token":"SECRET_PRIVATE_TOKEN","fixed":false,"note":"Water is still unavailable."}
```

Officer demo requests send `X-Demo-Admin-Key` header with a locally set value from `NIVARAN_DEMO_ADMIN_KEY`. This is not a production authorization mechanism; never create a public real-user deployment using it.

## Error semantics and failure rules

### Confirmation boundary on operational routes

| Route | Before citizen confirmation |
|---|---|
| `POST /api/intake/draft` and `POST /api/intake/clarify` | Return a recommendation. An ambiguous complaint can require further clarification. |
| `POST /api/agent/graph/run` | An admin can preview the workflow. An HTTP confirmation event with `confirmed: true` returns 403. The citizen confirms their server draft through its token-verified confirm route. |
| `POST /api/incident-members` and `POST /api/notifications` | A request targeting a server draft returns 409, including for a demo administrator. |

- 403: missing/wrong private credential, or protected-case general memory search forbidden.
- 404: unknown case/work order.
- 409: duplicate confirm, already completed work, invalid current state.
- 422: unknown category or invalid request body. Do not infer/force a category and create a live case on uncertain AI output.
- No "success" UI without confirmed server response; local offline drafts never have an official ID.
- Two copies of the same complaint should not be merged. Repeated work-order dispatch is idempotent.
- If services fail, show retry/manual review rather than fabricating results.

## Planned additions (NOT IMPLEMENTED)

`/api/intake/structure`, `/api/voice/transcribe`, `/api/agent/run`, `/api/incident-groups/review`, `/api/notifications/outbox`, `/api/observability/traces`, `/api/evidence/upload` — design these as reviewed additions. They must not silently replace current endpoints. The client adapters under `frontend/lib/` should remain compatible with this contract.
