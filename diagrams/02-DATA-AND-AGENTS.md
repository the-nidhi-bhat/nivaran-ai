# Data and planned agents

```mermaid
flowchart LR
  CAT[(30 categories / policy)] --> DB[(SQLite mock)]
  HIST[(800 synthetic grievances)] --> DB
  DIR[(20 synthetic departments)] --> DB
  WEB[Next.js citizen + officer] --> API[FastAPI /api]
  API --> DB
  API --> POLICY[Deterministic category policy]
  POLICY --> TOOL[Mock work-order tool]
  TOOL --> DB
  API --> INSIGHT[Lexical case memory + Radar + SLA]
  INSIGHT --> DB
  API -.-> AGENT[Future LangGraph and embeddings]
  AGENT -.-> TRACE[Future privacy-safe Langfuse]
```
