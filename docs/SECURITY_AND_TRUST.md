# Trust, policy and security boundaries

## Non-negotiable rules from organizer brief

1. Determine `sensitive`, `identity_hiding`, `auto_resolution_allowed`, department and SLA from the supplied **Category Master**; avoid hardcoded protected-category decisions.
2. **Never auto-close sensitive grievances** or identity-protected ones. Low-confidence or unclear cases go to protected human review.
3. Never let an AI summary or retrieved historical case override category policy.
4. Never silently merge two citizen grievances or remove their individual reference numbers, statuses or consent rights.
5. Never auto-reject complaints or determine legal liability.
6. Never present probability, synthetic observations, image similarity or officer assertions as independently proven outcomes.
7. No precise complainant addresses or personal identifiers in public dashboards, demo videos, tracing, analytics or sample prompts.
8. Any model/agent call must have a structured audit: actor, action, time, policy reason, tool outcome and IDs; **not private chain-of-thought**.

## Demo-only security decisions

- SQLite local persistence + randomly generated citizen secret token, stored as SHA-256 hash; do not save the raw token in public code or traces.
- Officer demo key is a convenient locally configured shared key, NOT real user authentication. Use production role-based auth before external deployment.
- `description_private` currently stored unencrypted in SQLite. Only synthetic content is permitted; protected real users must not use this app.
- Local offline drafts stored in IndexedDB are not encrypted. We block sensitive category offline drafts in the UI; production must design encrypted storage, retention, device loss recovery and consent.
- Simple regex redaction only handles some emails and phone numbers. It is not sufficient for public cloud traces, embeddings or live PII.
- Mock email domains (`.invalid`) and webhook IDs from CSV must NEVER be sent to. All routing is local simulation.

## ProofLock evidence model

- Work order *created* ≠ work completed.
- Officer clicking *completed* is an **assertion**; verify through authorized, independently sourced evidence as integrations evolve.
- For eligible routine cases, the starter requires completion assertion plus citizen `fixed=true`. Missing work, sensitive classification, and open dispute block closure.
- Silence is **not** consent. No automatic closure for non-response.
- Community incident group confirmation must never close another citizen's ticket.

## Future deployment prerequisites

Threat modeling, formal identity/role management, safe consent and guardian/proxy flows, encryption at rest, audit access controls, security tests, field validation with elders/low-literacy users, registered grievance authority partnership, retention/deletion requests, disaster/recovery and verified jurisdiction data.
