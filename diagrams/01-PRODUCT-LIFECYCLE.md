# Product lifecycle (works as Mermaid in GitHub and Obsidian)

```mermaid
flowchart TD
  C[Citizen: text, voice planned or Saathi assisted] --> N{Connectivity?}
  N -->|Offline| L[Setu: protected local TEXT draft, not submitted]
  L --> R[Reconnect: citizen resumes and reviews]
  N -->|Online| R
  R --> S[Server draft and citizen confirmation]
  S --> P{Category Master policy gate}
  P -->|Sensitive / uncertain| H[Human-only review]
  P -->|Routine allowed| D[Mock department work order]
  D --> M[Case memory + Radar + SLA watch]
  M --> O[Officer reports action + evidence]
  H --> O
  O --> V[ProofLock policy and review]
  V --> F{Citizen response}
  F -->|Disputes| X[Reopen and follow up]
  F -->|Confirms| Y{Eligible + evidence?}
  Y -->|Yes| Z[Close and audit]
  Y -->|No| H
  X --> O
```
