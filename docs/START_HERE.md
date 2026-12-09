# Start here

This repository contains NIVARAN AI, a synthetic Nanded district hackathon
demonstration. It is not a government service and has no verified public
deployment.

## Recommended reading order

1. [Root README](../README.md) — project overview, Windows quick start, tests,
   screenshots, and current limitations.
2. [Product scope](PRODUCT_SCOPE.md) — what is implemented and what remains
   advisory or unverified.
3. [Architecture](ARCHITECTURE.md) — current local runtime and workflow
   diagrams.
4. [API contract](API_CONTRACT.md) — stable FastAPI routes and request/status
   boundaries.
5. [Security and trust](SECURITY_AND_TRUST.md) — server-side authorization,
   protected-case handling, privacy, and deterministic policy.
6. [Documentation index](INDEX.md) — protocols, test evidence, contributor
   records, and historical handoffs.

## Current implementation boundaries

- The bundled grievance/category/department examples are synthetic.
- `POST /api/grievances` creates a server draft; citizen confirmation is a
  separate step.
- Category Master policy and server authorization control routing. LLM output
  is advisory and not release-certified for category quality.
- Voice transcription is consent-gated local inference; human EN/HI/MR
  WER/CER is pending.
- Offline IndexedDB drafts are local and are not submissions.
- Langfuse ingestion, public synthetic trace verification, and independent
  model/incident evaluations remain pending.

Use the isolated browser acceptance runner only with the documented local
dependencies and fresh synthetic fixtures. Do not send mock contacts or
webhook IDs externally. Do not commit credentials, local databases, model
weights, or human recordings.
