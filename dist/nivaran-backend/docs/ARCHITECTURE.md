# Architecture — gradual move from tested mock to agentic system

```mermaid
flowchart TD
  U[Citizen/Assisted User] --> PWA[Next.js PWA: accessible text, local drafts]
  Officer[Authorized demo officer] --> Panel[Officer command UI]
  PWA --> API[FastAPI DTO + token auth]
  Panel --> API
  API --> DB[(SQLite mock -> Postgres later)]
  API --> Gate[Pure Python Category Master policy gate]
  Gate --> Actions[Idempotent work order actions]
  Actions --> DB
  API --> Lookup[Case Memory: lexical now / embeddings later]
  Lookup --> DB
  API --> Radar[RootCause Radar candidate groups]
  Radar --> DB
  API --> SLA[SLA Rescue: due-date now / model later]
  SLA --> DB
  Actions --> Proof[ProofLock: completion + citizen response]
  Proof --> DB
  API --> Audit[Local audit events; privacy-safe Langfuse later]
  Audit --> DB
  Later[LangGraph agent coordination FUTURE] -.-> Gate
  Later -.-> Lookup
  Later -.-> Actions
```

## Trust boundary

LLM/agents may **recommend** classifications, summaries, similarity candidates and action intents. Authorization is deterministic Python/DB logic. Sensitive and identity-hidden categories cannot auto-close. Officer action and citizen response have separate actors. No raw PII or hidden reasoning in traces. Demo-key officer authorization is insufficient for public deployment.

## State lifecycle

```mermaid
stateDiagram-v2
  [*] --> DRAFT: server draft created
  DRAFT --> ASSIGNED: citizen confirms, routine policy
  DRAFT --> HUMAN_REVIEW: citizen confirms, protected policy
  ASSIGNED --> AWAITING_CITIZEN: officer completion assertion
  AWAITING_CITIZEN --> CLOSED: eligible + citizen confirms + ProofLock
  ASSIGNED --> REOPENED: citizen disputes
  AWAITING_CITIZEN --> REOPENED: citizen disputes
  HUMAN_REVIEW --> HUMAN_REVIEW: no automatic closure
  REOPENED --> REOPENED: requires authorized rework
```

## Data join keys

- `history_cases.category_id -> categories.category_id`
- `history_cases.department_id -> departments.department_id`
- `categories.responsible_department_id -> departments.department_id`

Keep CSV IDs unchanged in original sources. Approved future schema changes get a migration and update `docs/API_CONTRACT.md` first.

## Integration seams

- `backend/app/agents/`: future LangGraph structured state, explicit nodes and typed tool calls.
- `backend/app/retrieval/`: future multilingual embeddings + vector storage; maintain category-policy separation and protected data filtering.
- `backend/app/insights.py`: actual **lexical**/category-baseline retrieval and candidate/SLA calculations.
- `backend/app/observability/`: future Langfuse; no raw prompts/PII exposed in public traces.
- `backend/app/voice/`: future optional STT/TTS, transcription review, multilingual coverage metrics.
- `frontend/lib/offline.ts`: IndexedDB text drafts. Add encryption and authenticated draft ownership before real sensitive use.
- `backend/app/main.py`: existing `/api/` implementation baseline. Split into routers only with coordinated import and tests.

## Why not a pile of loosely connected fake agents?

The first reliable artifact must be one end-to-end working path. New AI modules should gradually replace specific baselines behind tested interfaces and the deterministic safety gate, not split into competing endpoints or duplicate data sources.
