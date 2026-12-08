# START HERE — NIVARAN-AI code starter

**This is the code repository starter**, not the separate private Obsidian vault.

Read in order: [[README]] (or root README on GitHub), `docs/PRODUCT_SCOPE.md`, `docs/ARCHITECTURE.md`, `docs/FEATURE_INVENTORY.md`, `docs/API_CONTRACT.md`, and `docs/SECURITY_AND_TRUST.md`.

**Scope:** Nanded synthetic district demo, 30 categories + 800 history + 20 departments. Configurable architecture can be extended with validated data; it does not currently serve India-wide real cases.

**Launch:** Python backend first; Next.js frontend in separate terminal. Both instructions are in root README. No real API keys or paid services needed for current vertical slice.

**Working:** deterministic policy, persisted drafts/confirmations, mock routing, ProofLock closure/dispute, local officer queue, lexical case memory, simple incident/SLA baselines, local offline text drafts, and local-only audio preview.

**Not working yet:** actual voice transcription, LangGraph agents, embedding RAG, trained SLA predictor, external notifications, and Langfuse public tracing. Refer to `docs/IMPLEMENTATION_ROADMAP.md` for stages.

**Before sharing:** Run backend tests, review `.env` safety, then push a reviewed change to the existing repository. Do not copy the private Obsidian Team Vault into the public code repository.
