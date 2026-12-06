# NIVARAN QA Browser Acceptance

## Environment

- Backend: `http://127.0.0.1:8001`
- QA frontend: `http://127.0.0.1:5174`
- Branch: `qa/nivaran-v4-functional`
- Database: isolated synthetic `qa-nivaran.sqlite3`
- Geographic database: separately supplied read-only V2 SQLite asset
- Geographic checksum: `C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`
- Geographic size: `408752128` bytes

## Browser verification

| Scenario | Result | Evidence |
|---|---|---|
| Public landing | PASS | Backend online status; four role navigation summary |
| Citizen sign-in | PASS | Server response supplied `role=citizen` |
| Multilingual intake/AI draft | PASS | English complaint returned C003, E5 retrieval, `real_execution=true` LangGraph preview in 841 ms |
| Citizen server draft | PASS | `NIV-E79FE6DF0D` persisted as DRAFT, jurisdiction RESOLVED |
| Explicit confirmation | PASS | HTTP 200; status became ASSIGNED |
| Officer sign-in | PASS | Server supplied `role=officer` |
| Officer queue | PASS | D002 Nanded officer saw the exact D002 case and work order |
| Officer workbench | PASS | HTTP 200 for the persisted grievance |
| Work-order completion | PASS | HTTP 200 completion assertion |
| Citizen feedback | PASS | HTTP 200; dashboard showed `CLOSED` and `status_counts.CLOSED=1` |
| Regional admin sign-in | PASS | Server supplied `role=regional_admin` |
| Regional dashboard | PASS | HTTP 200 |
| Auditor sign-in | PASS | Server supplied `role=auditor` |
| Auditor mutation rejection | PASS | Valid grievance ID and `PATCH` returned 403 |
| Diagnostics health | PASS | Live backend health and API configuration displayed |
| Fresh dynamic citizen registration | PASS | Browser selected Nanded/Bhokar and `VILLAGE:912935`, receiving HTTP 201 |
| Account recovery | PASS | Recovery code issued and public reset returned 200; old password rejected |
| Setu synchronization | PASS | Browser sync returned accepted receipt and lost-receipt GET returned 200 |
| Saathi consent | PASS | Owner grant 201, helper draft 200, owner revoke 200 |
| Browser voice upload | PASS | Actual faster-whisper transcription returned 200 and populated editable complaint in 7470 ms |

## Persisted lifecycle

The browser run created and closed:

- Grievance: `NIV-E79FE6DF0D`
- Category: `C003`
- District: `485`
- Subdistrict: `4102`
- Locality: `VILLAGE:544811`
- Work order: `d2d05807-fa89-4594-b664-2d584f28f6f0`
- Terminal status: `CLOSED`
- Citizen notification count: `3`

This is synthetic operational data and must not be reused as real citizen evidence.

## Remaining browser work

- Microphone/audio upload end-to-end: contract implemented; genuine labeled human audio unavailable.
- Public observability: no authorized public provider/account configured.
- 150-case sealed-label scoring: intentionally not performed.
- Production frontend: not modified.

## Startup

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start_qa.ps1
```

Stop:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\stop_qa.ps1
```

Open `http://127.0.0.1:5174`, Swagger `http://127.0.0.1:8001/docs`.
