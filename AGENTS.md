# NIVARAN — shared instructions for ALL coding assistants

Read `README.md`, `docs/PRODUCT_SCOPE.md`, `docs/API_CONTRACT.md`, `docs/SECURITY_AND_TRUST.md`, and `docs/CONTRIBUTING.md` **before** changing files. The private Obsidian Team Vault is supplemental planning; the canonical API contract lives here in `docs/API_CONTRACT.md`.

- Build against actual files; never invent route names, datasets, service credentials, test outputs, published research statistics, or progress.
- Keep the present FastAPI `/api/...` paths stable unless all consumers, tests and the contract are intentionally migrated in the same reviewed change.
- Use the Category Master for `sensitive`, `identity_hiding`, `auto_resolution_allowed`, SLAs, and department mapping. Never hardcode protected IDs as authorization policy.
- The dataset is **synthetic Nanded district demonstration data**, not official records. Do not send email/WhatsApp or trigger mock webhook IDs externally.
- Never auto-close a sensitive or identity-protected case. Never silently merge individual complaints. Never let an LLM override deterministic policy or citizen confirmation.
- `POST /api/grievances` creates a server draft; `/confirm` is required. Offline IndexedDB drafts are **not** server submissions.
- No cloud AI provider should receive raw PII; minimize and mask before prompts, embeddings or traces. Do not log hidden chain-of-thought. Trace structured policy reasons and tool outcomes only.
- This repo must remain usable without paid APIs, billing accounts, or external hosting. If an optional integration needs credentials, provide an offline/manual fallback and a `.env.example` variable, never a secret value.
- Don't modify shared components outside your owned feature without coordination. Prefer small reviewable commits and tests after every stage; no force push or direct push to protected `main`.
- Finish every coding session with: changed files, commands run + exact results, current working features, unfinished items, API/schema changes, blocker/next steps, branch/commit status.

When asked to implement a "whole site" or "all features", distinguish truthful working software from placeholder integrations. Prioritize accessible end-to-end flows and safe failure handling.
