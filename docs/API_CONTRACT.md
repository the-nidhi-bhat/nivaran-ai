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

## Geographic reference API (`/geography`)

Read-only reference endpoints backed by the frozen Session 2 V2 SQLite snapshot. Set `NATIONAL_DB_PATH` to override the default snapshot path. Connections use the SQLite URI `mode=ro&immutable=1` plus `PRAGMA query_only=ON`; the API never writes to the snapshot. If the snapshot cannot be opened, routes return `503` instead of falling back to guessed data.

Stable identifiers are `geo_id` (numeric reference key) and the entity business code (`official_code`, `district_code`, `subdistrict_code`, `locality_code`, `ward_code`, `pri_code`, `village_code`, `pincode`). Codes are scoped to their entity type. Lists and searches accept `page` (>= 1) and `limit` (1..100, default 50) and include:

```json
{"pagination": {"page": 1, "limit": 50, "total": 0, "returned": 0, "pages": 0}}
```

| Method | Path | Notes |
|---|---|---|
| GET | `/geography/regions` | List active regions. |
| GET | `/geography/regions/{region_code}` | Region by `official_code`, `iso_code` or `geo_id`. |
| GET | `/geography/districts` | Districts with region context. |
| GET | `/geography/districts/{district_code}` | District detail. |
| GET | `/geography/states/{state_code}/districts` | Districts in a region. |
| GET | `/geography/subdistricts` | Taluks with district and region context. |
| GET | `/geography/subdistricts/{subdistrict_code}` | Taluk detail. |
| GET | `/geography/states/{state_code}/subdistricts` | Taluks in a region. |
| GET | `/geography/districts/{district_code}/subdistricts` | Taluks within a district. |
| GET | `/geography/localities` | Localities. |
| GET | `/geography/localities/{locality_code}` | Locality detail. |
| GET | `/geography/states/{state_code}/localities` | Localities in a region. |
| GET | `/geography/subdistricts/{subdistrict_code}/localities` | Localities within a taluk. |
| GET | `/geography/municipalities` | ULB localities (`area_type` `ULB_*`); optional `district_code`. |
| GET | `/geography/ulb-wards` | Optional `ward_code` prefix and `locality_geo_id`. |
| GET | `/geography/ulb-wards/{ward_code}` | Ward detail. |
| GET | `/geography/pri-bodies` | Optional `pri_code`, `district_code`, `parent_pri_code`. |
| GET | `/geography/pri-bodies/{pri_code}` | PRI detail. |
| GET | `/geography/village-mappings` | Optional `village_code`, `pri_code`. |
| GET | `/geography/village-mappings/{village_code}` | Paginated mappings for a village. |
| GET | `/geography/pin-mappings` | Optional 1-6 digit `pincode` prefix. |
| GET | `/geography/pin-mappings/{pincode}` | Exactly six digits; paginated mappings. |
| GET | `/geography/search` | `query` 1..120 chars; optional `entity_type` = `region`, `district`, `subdistrict`, `locality`. |
| GET | `/geography/hierarchy/{location}` | Exact name/code lookup; optional `entity_type`. |
| POST | `/geography/validate-incident-location` | Query params `district_code`, optional `locality_code`. |

Most list routes return `{<key>: [...], pagination}` and detail routes return the entity object; PIN and village-mapping details return the paginated wrapper. `search` returns `results` plus `pagination`.

`hierarchy` returns `resolution: "resolved"` with a `region > district > subdistrict > locality` chain, or HTTP 200 with `resolution: "ambiguous"` / `"empty_page"` and `results` when it cannot identify exactly one match. It never guesses a parent. Missing locations return 404.

`validate-incident-location` is advisory and always returns HTTP 200. It reports `valid`, `operationally_authorized` (always `false`), `supporting_records`, and a `reason` such as `ADMINISTRATIVE_MATCH`, `UNKNOWN_LOCATION`, `QUARANTINED`, or `DISTRICT_UNRESOLVED_OR_MISMATCH`. It must not be used as authorization to act.

Errors: 404 for unknown entity codes or locations, 422 for invalid pagination or search/PIN input on the routes that accept them, and 503 when the snapshot is unavailable.

## Planned additions (NOT IMPLEMENTED)

`/api/intake/structure`, `/api/voice/transcribe`, `/api/agent/run`, `/api/incident-groups/review`, `/api/notifications/outbox`, `/api/observability/traces`, `/api/evidence/upload` — design these as reviewed additions. They must not silently replace current endpoints. The client adapters under `frontend/lib/` should remain compatible with this contract.
