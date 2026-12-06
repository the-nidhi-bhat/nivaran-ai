# Known limitations to preserve trust

- The supplied 30/800/20 records are synthetic, not India-wide or official grievances.
- No real government department integration or contact is performed.
- Demo officer key is NOT production authentication, RBAC, or secure staff identity.
- Raw descriptions in SQLite are not encrypted; only synthetic text is allowed.
- Offline IndexedDB text drafts are not encrypted. Protected cases are disabled for local save in the UI. Ephemeral browser audio preview is available, but offline audio persistence, automatic background sync and voice transcription aren't connected.
- One can record a completion assertion, but that cannot independently prove physical repair.
- Current baseline lexical case retrieval is not embeddings/vector RAG.
- Current incident groups use category + broad locality and need time/semantic thresholds + approval workflow.
- Current SLA rescue uses due-date rules; no predictive ML metrics can be claimed.
- LangGraph, Langfuse public traces, real translations for the full workflow and real citizen testing are pending.
- Next.js UI requires dependency installation and browser-based validation on the team's machines; consult `TEST_REPORT.md`.
- Existing in-repo legacy HTML fallback is a different, simpler UI on FastAPI `/` and should not be represented as Next.js.
