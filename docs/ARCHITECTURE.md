# NIVARAN AI architecture

This document describes the local synthetic demonstration as implemented in
the repository. It is not a production deployment design. The canonical route
and data contracts are in [API_CONTRACT.md](API_CONTRACT.md); policy boundaries
are in [SECURITY_AND_TRUST.md](SECURITY_AND_TRUST.md).

## 1. System architecture

```mermaid
flowchart LR
  Citizen["Citizen"] --> Frontend["Next.js portals"]
  Officer["Officer"] --> Frontend
  Admin["Regional administrator"] --> Frontend
  Auditor["Auditor"] --> Frontend
  Frontend --> API["FastAPI /api boundary"]
  API --> Auth["Bearer authentication"]
  Auth --> Scope["Role, ownership and jurisdiction checks"]
  Scope --> Services["Application services"]
  Services --> Policy["Deterministic Category Master policy"]
  Services --> Graph["LangGraph workflow"]
  Graph --> Policy
  Services --> Memory["Case Memory retrieval"]
  Memory --> Filter["Protected-record access filter"]
  Services --> Orders["Work orders and ProofLock"]
  Services --> Audit["Trust Trail and local audit events"]
  Services --> Notices["Local notification records"]
  Services --> Geo["Read-only geographic reference"]
  Policy --> DB[("SQLite operational database")]
  Filter --> DB
  Orders --> DB
  Audit --> DB
  Notices --> DB
  Services --> Evidence["Authorized private evidence storage"]
  Evidence --> DB
  Services -. optional cached local model .-> LLM["LLM inference"]
  LLM --> Advisory["Unvalidated advisory only"]
  Advisory --> Frontend
  Services -. optional private sanitized export .-> Langfuse["Langfuse"]
```

The local model has no direct database, authorization, routing, work-order, or
closure tool. Private evidence is separately access-controlled; only metadata
and integrity references are represented in the application database. The
geographic reference is external to the repository and opened read-only.
Langfuse is optional and is not configured in the default environment.

## 2. Agentic intake and decision boundary

```mermaid
flowchart TD
  Input["Citizen text"] --> Intake["POST /api/intake/draft"]
  Voice["Consented voice recording"] --> STT["Local cached Faster-Whisper"]
  STT --> Transcript["Editable transcript"]
  Transcript --> Intake
  Intake --> Graph["LangGraph intake and clarification"]
  Graph --> Classifier["Deterministic intake classifier"]
  Graph -. optional .-> Model["Qwen advisory"]
  Model --> Advice["Unvalidated summary or suggestion"]
  Classifier --> Draft["Editable server-facing recommendation"]
  Advice --> Draft
  Draft --> Review["Citizen reviews or clarifies"]
  Review --> Pause["Graph pauses before citizen confirmation"]
  Pause --> Create["POST /api/grievances creates server draft"]
  Create --> Confirm["Owner confirms through /confirm"]
  Confirm --> Auth["Server validates identity or tracking token"]
  Auth --> Gate["Category Master and deterministic Policy Gate"]
  Gate --> Decision{"Policy outcome"}
  Decision -->|"Eligible routine case"| Work["Persist mock work order"]
  Decision -->|"Protected or uncertain"| Human["Human review; no auto-close"]
  Decision -->|"Missing/invalid category or scope"| Abstain["Safe abstention or unassigned review"]
  Work --> Audit["Persist outcome and Trust Trail event"]
  Human --> Audit
  Abstain --> Audit
```

`category_output_status: valid` means that a model response passed its
structured-output and Category Master identifier checks. It does **not** mean
that the model chose the correct category. The UI does not use a model category
as its displayed deterministic proposal. The only filing and routing boundary
is the authenticated/token-verified citizen confirmation path.

## 3. ProofLock grievance lifecycle

```mermaid
stateDiagram-v2
  [*] --> DRAFT: server draft created
  DRAFT --> ASSIGNED: citizen confirms and policy allows
  DRAFT --> HUMAN_REVIEW: protected or unresolved scope
  ASSIGNED --> AWAITING_CITIZEN: officer completion assertion
  AWAITING_CITIZEN --> CLOSED: eligible case and citizen confirms
  AWAITING_CITIZEN --> REOPENED: citizen disputes
  ASSIGNED --> REOPENED: citizen disputes
  AWAITING_CITIZEN --> PARTIALLY_RESOLVED: citizen reports partial outcome
  PARTIALLY_RESOLVED --> ASSIGNED: authorized corrective work
  REOPENED --> ASSIGNED: authorized corrective work
  HUMAN_REVIEW --> ASSIGNED: authorized human review permits routing
  HUMAN_REVIEW --> HUMAN_REVIEW: human-only handling continues
```

These are grievance states, not proof of physical repair. `CLOSED` records an
eligible policy path plus an explicit citizen confirmation. Sensitive and
identity-protected cases are never automatically closed. An officer completion
is an assertion, not independent verification.

## 4. End-to-end grievance sequence

```mermaid
sequenceDiagram
  actor Citizen
  participant Web as Next.js
  participant API as FastAPI
  participant Policy as Category Master gate
  participant DB as SQLite
  actor Officer
  actor Auditor

  Citizen->>Web: Describe issue and review recommendation
  Web->>API: POST /api/intake/draft
  API->>API: Run advisory graph, then pause before confirmation
  API-->>Web: Draft recommendation, submission not complete
  Citizen->>Web: Review and confirm server draft
  Web->>API: POST /api/grievances
  API->>DB: Persist DRAFT
  Web->>API: POST /api/grievances/{gid}/confirm
  API->>API: Verify owner or tracking token
  API->>Policy: Read Category Master flags and deterministic rules
  Policy->>DB: Persist policy snapshot and authorized route
  API-->>Web: ASSIGNED or HUMAN_REVIEW
  Officer->>API: Claim work order and submit completion assertion
  API->>DB: Persist work order, evidence metadata and audit event
  API-->>Web: AWAITING_CITIZEN
  Citizen->>API: POST /api/grievances/{gid}/feedback (not resolved)
  API->>DB: Reopen same grievance and retain history
  Officer->>API: Create corrective action and complete new work order
  API->>DB: Persist corrective work and new assertion
  Citizen->>API: Confirm current eligible outcome
  API->>DB: Persist citizen verification and policy result
  Auditor->>API: Read in-scope audit and Trust Trail
  API-->>Auditor: Read-only, filtered records
```

The citizen draft and `/confirm` are separate operations. The exact request
fields, authorization variants and status outcomes remain defined by
[API_CONTRACT.md](API_CONTRACT.md).

## 5. Setu offline synchronization

```mermaid
flowchart TD
  Shell["Previously cached production PWA shell"] --> Offline{"Connectivity"}
  Offline -->|"Unavailable"| Local["Save eligible text draft in IndexedDB"]
  Local --> Label["Show NOT SUBMITTED"]
  Label --> Reconnect["Reconnect and authenticate"]
  Offline -->|"Available"| Reconnect
  Reconnect --> Review["Citizen resumes and reviews draft"]
  Review --> Sync["POST /api/setu/sync with stable operation IDs"]
  Sync --> Deduplicate["Return existing receipt for repeated operation"]
  Deduplicate --> ServerDraft["Persist owner-scoped server draft"]
  ServerDraft --> Confirm["Citizen explicitly confirms"]
  Confirm --> Policy["Deterministic policy and routing"]
  Sync --> Retry["Surface retry or service error"]
```

Offline drafts are local text, are not encrypted in this prototype, and are
not submissions. Protected offline drafts are disabled. The service worker is
registered for production builds; `next dev` is not proof of offline behavior.
Setu synchronization is authenticated and idempotent.

## 6. Security architecture

```mermaid
flowchart LR
  Actor["Authenticated actor"] --> Session["Bearer-session validation"]
  Session --> Role["Server role check"]
  Role --> Resource["Ownership and jurisdiction check"]
  Resource --> Protected{"Protected case?"}
  Protected -->|"Yes"| Delegation["Explicit scoped human-review delegation"]
  Protected -->|"No"| Policy["Deterministic workflow policy"]
  Delegation --> Redact["Sanitized review context"]
  Policy --> Evidence["Evidence authorization"]
  Redact --> Evidence
  Evidence --> Mutation["Allowed case/work-order operation"]
  Role --> Auditor["Auditor read-only routes"]
  Auditor --> AuditView["In-scope redacted audit view"]
  Mutation --> AuditLog["Persist structured audit outcome"]
```

Role and resource checks are enforced by the API, not the browser. Citizens
are limited to owned cases; officers and regional administrators are limited
to validated scope; auditors are read-only. Protected access requires explicit
delegation for eligible staff and remains human-only. See
[SECURITY_AND_TRUST.md](SECURITY_AND_TRUST.md) for precise restrictions.

## 7. Case Memory retrieval

```mermaid
flowchart TD
  Query["Authorized routine-case query"] --> Privacy["Redact and filter access"]
  Privacy --> Exclude["Exclude protected historical records"]
  Exclude --> BM25["Unicode-aware BM25"]
  Exclude --> E5["Optional cached multilingual E5"]
  BM25 --> Fusion["Reciprocal-rank fusion when both paths run"]
  E5 --> Fusion
  BM25 --> Fallback["BM25-only fallback when E5 is unavailable"]
  Fusion --> Threshold["Development thresholds and relevance filtering"]
  Fallback --> Threshold
  Threshold --> Advisory["Advisory evidence with method and fallback label"]
  Advisory --> Human["Authorized human review"]
```

The current development thresholds are cosine `0.84` and BM25 `4.0`; they are
not production-calibrated. Retrieval does not authorize actions or replace
Category Master policy. The recorded small public-control benchmarks are not
independent sealed evaluation.

## 8. SQLite relationship diagram

This is the operational core from `backend/schema.sql`; authentication,
authorization, LangGraph checkpoint, and ProofLock extension tables are
additive runtime migrations and are not represented as a complete schema
inventory here. Every edge below corresponds to an actual declared foreign key
in the schema file.

```mermaid
erDiagram
  CATEGORIES {
    string category_id PK
  }
  DEPARTMENTS {
    string department_id PK
  }
  HISTORY_CASES {
    string grievance_id PK
    string category_id FK
    string department_id FK
  }
  GRIEVANCES {
    string grievance_id PK
    string category_id FK
    string department_id FK
  }
  WORK_ORDERS {
    string work_order_id PK
    string grievance_id FK
    string department_id FK
  }
  AUDIT_EVENTS {
    string event_id PK
    string grievance_id FK
  }
  INCIDENT_GROUPS {
    string incident_id PK
  }
  INCIDENT_MEMBERS {
    string incident_id PK
    string grievance_id PK
  }
  NOTIFICATIONS {
    string notification_id PK
    string grievance_id FK
  }
  CLOSURE_CONTRACTS {
    string contract_id PK
    string grievance_id FK
  }
  DISPUTE_RECORDS {
    string dispute_id PK
    string grievance_id FK
  }
  CITIZEN_EVIDENCE {
    string evidence_id PK
    string grievance_id FK
  }
  CATEGORIES ||--o{ HISTORY_CASES : category_id
  DEPARTMENTS ||--o{ HISTORY_CASES : department_id
  CATEGORIES ||--o{ GRIEVANCES : category_id
  DEPARTMENTS ||--o{ GRIEVANCES : department_id
  GRIEVANCES ||--o{ WORK_ORDERS : grievance_id
  DEPARTMENTS ||--o{ WORK_ORDERS : department_id
  GRIEVANCES ||--o{ AUDIT_EVENTS : grievance_id
  INCIDENT_GROUPS ||--o{ INCIDENT_MEMBERS : incident_id
  GRIEVANCES ||--o{ INCIDENT_MEMBERS : grievance_id
  GRIEVANCES ||--o{ NOTIFICATIONS : grievance_id
  GRIEVANCES ||--o| CLOSURE_CONTRACTS : grievance_id
  GRIEVANCES ||--o{ DISPUTE_RECORDS : grievance_id
  GRIEVANCES ||--o{ CITIZEN_EVIDENCE : grievance_id
```

The `categories.responsible_department_id` mapping is validated during data
ingestion but is not declared as a SQL foreign key in this file, so no such
edge is drawn. Runtime migrations may add tables not shown above.

## 9. Development and deployment boundary

```mermaid
flowchart LR
  Browser["Local browser"] --> Next["Next.js dev or production server"]
  Next --> API["FastAPI on loopback"]
  API --> SQLite[("Local SQLite demo DB")]
  API --> CSV["Synthetic Category Master and demo CSVs"]
  API --> Geo[("Generated synthetic demo geography<br/>or operator read-only override")]
  API --> Private["Local private evidence storage"]
  API -. optional cached weights .-> Model["Local Qwen, E5 or Faster-Whisper"]
  API -. optional configured export .-> Trace["Private Langfuse project"]
  CI["GitHub Actions"] --> Tests["Backend and synthetic-data tests"]
```

The standard demo can run without paid APIs, cloud inference, external
hosting, or Langfuse. The synthetic geography reference is generated locally
from repository source and is not committed; an authorized operator dataset
remains an optional explicit override. Model weights are not committed. No
public deployment or production hosting environment is verified.
