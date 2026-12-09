# AI architecture and authority boundaries

NIVARAN's AI components assist with intake, retrieval, and transcription.
They do not authorize a grievance route, change a protected-case decision,
mutate a work order, or verify a resolution. The API contract and security
model remain authoritative.

## Intake and classification

1. `/api/intake/draft` prepares an editable recommendation and can call the
   configured LangGraph flow. Voice transcripts, when used, are editable
   input and are reviewed before intake.
2. Deterministic classifier and Category Master rules provide the
   authoritative candidate and policy facts. An optional local Qwen response
   may supply structured advisory data.
3. `category_output_status: valid` means only that structured output and a
   Category Master identifier passed validation. It does not certify that the
   semantic category is correct.
4. `POST /api/grievances` creates a server draft. `/confirm` remains a
   separate, authenticated or token-verified citizen confirmation boundary
   before routing and work-order actions.
5. Protected or uncertain cases follow deterministic human-review and
   abstention policy. No LLM output can override policy or citizen
   confirmation.

See the actual implementation in
[`backend/app/intake/`](../backend/app/intake/),
[`backend/app/llm/`](../backend/app/llm/),
[`backend/app/agents/langgraph_orchestration.py`](../backend/app/agents/langgraph_orchestration.py),
and [`backend/app/policy.py`](../backend/app/policy.py).

## Retrieval

Case Memory is served through `GET /api/officer/case-memory/{gid}`. The API
checks access to the requested grievance, blocks general-memory access for a
protected grievance, excludes protected historical records, and returns
redacted supporting metadata rather than raw complaint text. BM25 is the
deterministic baseline; cached multilingual E5 and hybrid retrieval are
optional. Retrieval output is advisory only.

Public synthetic controls reported BM25 Recall@1 0.917, Recall@3/5 1.000,
MRR@5 1.000; dense E5 Recall@1/3/5 0.833 and MRR@5 0.833; hybrid Recall@1
0.917, Recall@3/5 1.000, MRR@5 1.000. These small public controls are not an
independent incident-similarity evaluation. See
[`reports/gate_verification_2026-12-08.json`](../reports/gate_verification_2026-12-08.json)
and [`backend/app/retrieval/`](../backend/app/retrieval/).

## Voice

`POST /api/voice/transcribe` requires explicit consent, accepts supported
audio uploads, and returns local Faster-Whisper output for citizen review.
It does not submit a grievance. The model transcript can be corrected; an
unavailable model must not be represented as a successful transcription.
Functional smoke execution is verified, but human multilingual WER/CER is
pending. Follow the [consented voice protocol](HUMAN_VOICE_PROTOCOL.md).

## Measured Qwen result and status

The local adapter's default model identifier is Qwen2.5-1.5B-Instruct when
local inference is enabled. The measured category benchmark used a separate
Qwen 0.5B model; its results do not certify the 1.5B model. That Qwen 0.5B
benchmark made 12 genuine local calls. The improved prompt
produced 2 structurally valid Category Master identifiers but 0 semantically
correct categories. Deterministic classification matched 10/12 public
controls. This is evidence of execution, not acceptable classification
quality; Qwen classification is not release-certified and remains advisory.
The separate Qwen2.5-1.5B-Instruct comparison made 12 genuine calls, produced
0 valid category identifiers, and had 120.859 seconds subsequent median
latency. Neither run is an independent sealed evaluation.

The user interface distinguishes genuine model execution, cached advice,
invalid or failed output with deterministic fallback, and disabled inference.
Model-free acceptance tests validate workflow behavior only; they do not
validate Qwen or E5 quality.

## Privacy and observability

The default demonstration can run without a paid or cloud AI provider. Do not
send raw PII to cloud models, embeddings, or traces. Minimize and mask data
before optional prompts or telemetry. No hidden chain-of-thought is logged.
Langfuse is optional; genuine private ingestion and public synthetic trace
verification remain pending. See [Langfuse setup](LANGFUSE_SETUP.md) and
[security and trust](SECURITY_AND_TRUST.md).
