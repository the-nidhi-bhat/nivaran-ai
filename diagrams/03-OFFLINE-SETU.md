# Offline Setu truth

```mermaid
flowchart TD
  APP[Previously loaded PWA shell] --> OFF{Internet?}
  OFF -->|No| LOCAL[Save eligible text draft in IndexedDB]
  LOCAL --> LABEL[Display NOT SUBMITTED]
  LABEL --> ONLINE[Reconnect and resume]
  OFF -->|Yes| ONLINE
  ONLINE --> REVIEW[Citizen reviews and sends server draft]
  REVIEW --> CONFIRM[Citizen confirms server draft]
  CONFIRM --> ID[Backend assigns tracking ID and policy route]
```
