# NIVARAN GitHub Publication Readiness

## Branches

- Backend: `integration/nivaran-v4-unified`
- QA: `qa/nivaran-v4-functional`
- Repository: `https://github.com/the-nidhi-bhat/nivaran-ai`

## Verified publication

- Backend remote SHA: `7dba09da0f97c84202c6a27708888d30bf1ee3c4`
- QA remote SHA: `5fee053f67d63746a80224db62b6b85944e6c530`
- Backend branch URL: `https://github.com/the-nidhi-bhat/nivaran-ai/tree/integration/nivaran-v4-unified`
- QA branch URL: `https://github.com/the-nidhi-bhat/nivaran-ai/tree/qa/nivaran-v4-functional`
- Publication status: Successfully pushed; no main merge or force-push.

## 11-item release report

| Item | Status | Evidence |
|---|---|---|
| Genuine alternative LLM | [ ] Not verified | No suitable cached alternative; provider none remains verified startup |
| Independent multilingual evaluation | [ ] Pending | 32 development fixtures are not independent |
| Hindi/Marathi voice inference | [ ] Partial | faster-whisper exists; no human Hi/Mr verification |
| Human WER/CER | [ ] Not measured | No licensed/consented labeled human corpus |
| Public judge trace | [ ] Not configured | Local/guarded OTLP exists; public URL needs account authorization |
| Bootstrap authentication secured | [x] Header-only verified | Missing/wrong secret rejected; body-only payload rejected; replay returns 409 |
| Mixed protected complaints | [ ] Partial | Existing safety tests need independent mixed/obfuscated regression expansion |
| All 52 requirements reconciled | [ ] Partial | Existing matrices require final evidence reconciliation |
| All 41 QA views functional | [ ] Partial | Core workflows exist; complete 41-view browser coverage remains incomplete |
| Backend and QA branches published | [ ] Pending approval | No push performed |
| Production frontend integrated | [ ] Authorized later phase | Team frontend and QA remain separate |

## Restricted outgoing content

Keep excluded:

- `.acceptance-private/`
- `.acceptance-traces/`
- `.nivaran-private/`
- Runtime SQLite, database journals and private traces
- `.env` and credentials
- Sealed evaluation labels
- Real citizen evidence
- `nivaran_geographic_handoff_v2.db`

## Publication commands

No remote command is executed before explicit approval.

```powershell
git push -u origin integration/nivaran-v4-unified
git push -u origin qa/nivaran-v4-functional
git ls-remote --heads origin integration/nivaran-v4-unified qa/nivaran-v4-functional
```

## Handover

Frontend teams receive:

- Backend branch and exact commit SHA
- `docs/API_CONTRACT.md`
- `docs/FRONTEND_INTEGRATION_MATRIX.md`
- `dist/nivaran-backend/openapi.json`
- Windows startup/setup scripts
- Separate geographic database distribution and checksum
