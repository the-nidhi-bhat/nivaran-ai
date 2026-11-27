# All planned feature blocks in one place

| Product block | What citizens / officers see | Module / planned seam | Starter truth |
|---|---|---|---|
| Multilingual intake | English/Hindi/Marathi copy + complaint form | `frontend/messages`, `/citizen` | partial strings + functional text |
| Voice capture | Record and review speech, transcribe, read back | `components/citizen/VoiceRecorder`, `backend/app/voice` | browser-local audio preview only; no backend STT |
| NIVARAN Setu | Offline access and local draft resume | `frontend/lib/offline.ts`, `public/sw.js` | basic text drafts, PWA production shell |
| NIVARAN Saathi | Consent-based assisted reporting | `/citizen`, `/help` | assistance UI only |
| Policy engine | Sensitive and uncertain case handling | `backend/app/policy.py` | deterministic working |
| Work orders | Department dispatch and mock status changes | `/api/grievances/...`, `/api/officer/...` | persisted mock working |
| Case memory | Similar past cases, IDs, rationale | `backend/app/insights.py` | lexical baseline, not vector RAG |
| RootCause Radar | Candidate incident groups and shared issue insights | `/api/officer/insights` | same-category/broad locality baseline |
| SLA Rescue | Due date and early warning | `/api/officer/insights` | deterministic due-date baseline |
| ProofLock | Evidence checks, dispute and feedback loop | `backend/app/policy.py`, `/track` | officer assertion + citizen confirmation |
| AI audit | Action actor, rule and explanation | `/api/officer/audit` | local structured events |
| LangGraph | Typed node orchestration | `backend/app/agents` | planned integration |
| Langfuse | Redacted live trace link | `backend/app/observability` | planned integration |
| Notifications | Simulated status updates | future outbox | planned integration, no sends |
| GIS / evidence analysis | Hotspots and optional before-after review | future UI | not connected |
| Nation-scale regions | District-specific config and verified jurisdiction | future adapters | district-configurable concept |
