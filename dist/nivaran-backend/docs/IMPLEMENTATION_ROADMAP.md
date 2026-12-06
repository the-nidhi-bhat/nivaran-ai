# Staged delivery roadmap — stages, NOT teammate assignments

**Selection milestone:** functional vertical demo target by **Dec 2**; screenshots, pitch, 2–5 minute demo video and public sanitized trace work on **Dec 3–4**; verify portal deliverables for **Dec 5**. **Final on-site HackFusion event** is a separate stage; check the official schedule and rules for permitted prebuilt code. These are planning targets, not guaranteed organizer requirements.

## Stage 0 — current runnable foundation

[✓] Source CSVs (30+800+20), source guide, schema joins; [✓] deterministic policy gate; [✓] citizen draft/confirm/token/track; [✓] mock work order/ProofLock/dispute; [✓] local audit; [✓] root Next UI routes and localization dictionary; [✓] basic IndexedDB offline text draft; [✓] baseline Radar, SLA and case memory.

## Stage 1 — selection demo must pass

- Run smoke test in **two terminals**: frontend + backend.
- Make citizen flow and officer dashboard responsive, translate critical screens, eliminate UI false-success states.
- Verify no regressions in 30-category policy tests.
- Produce three reproducible scenarios: eligible routine closure, sensitive protected review, and incident/SLA risk.
- Add proper audit-trace visualization with PII minimization. Langfuse public sanitized link is a required integration to verify, not already present.
- Evaluate accessibility with actual user observations; record limitations rather than fabricating impact.

## Stage 2 — actual agentic intelligence

- Structured multilingual intake (voice/text) with honest missing-field questions and citizen confirmation.
- LangGraph typed state machine (intake -> policy -> case memory -> radar -> allowed tools). Retry, tool failure and human interruption remain visible.
- Replace lexical retrieval with multilingual embeddings + top-k vector store and careful redaction before embedding.
- Replace simple grouping with semantic+locality+time candidate scoring, calibrated thresholds and **officer approval**.
- SLA Rescue: historical-duration baseline, chronological train/test split, calibrated breach-risk model, proactive persisted pre-breach escalation without leakage.
- Langfuse (or LangSmith) telemetry includes only sanitized structured decisions, policy rule IDs and action outcomes.

## Stage 3 — rural usability and reliability

- Real Marathi/Hindi/English end-to-end speech with confirmation and text fallback; offline audio **recording** (not offline AI processing), safe buffering and secure upload after reconnect.
- Saathi: helper identity/role/consent record, readback and protected-case handling.
- Setu: encrypted local drafts, sync confirmation, conflict/idempotency control, retries and offline-friendly status.
- Audio-spoken status, accessible icons and usability testing with elders/novice users.
- Rich ProofLock evidence review, authorized documentation and dispute outcomes.

## Stage 4 — expansion or real partnership, not a hackathon production claim

Official district-specific category directory; legal/privacy clearance; RBAC and PII encryption; public agency integration; translation quality assurance; real citizen field trials; monitoring/calibration across districts; audit and retention policies.

## Recommended definition of done for any change

1. Exact acceptance test stated.
2. API/schema contract changes reviewed.
3. Unit tests and relevant manual UI flow pass.
4. No unsafe sensitive closure or silent ticket merges.
5. Documentation updated: `WORKING`, `BASELINE`, `UI-ONLY`, or `NOT CONNECTED`.
6. Reviewable PR and rollback path.
