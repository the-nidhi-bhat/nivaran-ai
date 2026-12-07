# Independent Phase B Evaluation Manifest

**Owner:** OpenCode, independent evaluator.
**Prepared by:** Copilot, integration owner.
**Status:** Prepared; no independent scoring has been performed here.

## Candidate identity

- Current consolidated backend branch: `integration/nivaran-v4-final`.
- Consolidated backend source checkpoint: `f895f02895c556d7283e4ec07adb7c380def45ef`.
- This is a preparation reference, **not a Phase B freeze**. The E5-enabled
  regression and isolated Qwen/E5/Whisper measurements remain pending. The
  independent evaluator must select and record the final exact commit only
  after those gates and any resulting implementation changes are complete.
- Evaluate only a clean checkout of the exact candidate commit selected by the
  independent evaluator. Record the full `git rev-parse HEAD` and
  `git status --short` in the evaluator's report before running anything.
- The candidate's development inputs and synthetic Nanded district records are
  not official or production records.

## Scope and separation

- Use only authorized development controls and synthetic public records.
- OpenCode retains ownership of Phase B evaluation and any authorized access to
  independent labels.
- Copilot did not open, inspect, score or tune against sealed evaluation
  material. Do not copy sealed labels, identifiers or outputs into this
  repository.
- Do not use any evaluation result to weaken deterministic Category Master,
  authorization, protected-case or citizen-confirmation safeguards.

## Evidence to capture

For each run, record the exact commit, command, timestamp, runtime/model
configuration, input-set identifier and denominator, genuine model-call count,
valid/abstained/invalid/fallback counts, measured latency and resource scope.
Separate schema validity from semantic correctness. Report unavailable
measurements as `not_run` or `blocked`; do not infer them from route tests or
CPU-only behavior.

For intake, the public development harness is
`scripts/benchmark_intake_candidate.py`. Exercise language coverage, ambiguity,
missing facts, multiple issues, protected and emergency disclosures,
out-of-scope requests, prompt injection, malformed output, timeout and
unavailability. Keep deterministic policy and explicit citizen confirmation
authoritative.

For retrieval, use the public development controls in
`scripts/benchmark_final_case_memory.py` to compare BM25, dense E5 and hybrid
ranking only when the separate resource and exclusive-use gates are met. Record
relevance, negative-query rejection, protected-record exclusion, multilingual
incident grouping, geographic/temporal compatibility and measured latency.
Do not tune on independent evaluation cases.

- The legacy `evals/evaluation_harness.py` currently contains 20 development
  fixtures and 10 generated fixtures labeled as holdout. It is not the required
  150-case Phase B benchmark and must not be used to claim independent scoring.
  Keep the authorized Phase B material in the evaluator-only session.

## Baseline and outstanding evidence

- Recovered pre-correction Qwen evidence: 12 requests attempted, 11 genuine
  nonempty advisories, one timeout/fallback, zero validated category IDs among
  the 11 genuine results; deterministic category agreement was 10/12. The
  schema-constrained correction has no post-change model result yet.
- Model-free JSON Schema, intake and API regressions passed 82 tests. This is
  contract evidence, not model-quality evidence.
- Latest consolidated-candidate BM25 controls: Recall@1 0.917, Recall@3 1.000,
  Recall@5 1.000, MRR@5 1.000, negative rejection 3/3, 127 protected records
  excluded, median query latency 96.63 ms under observed system load. Dense and
  hybrid results are `not_run`.
- Genuine human-speech WER/CER, authorized Langfuse ingestion, public trace
  access and independent Phase B scores remain `blocked` pending their stated
  external prerequisites.

No values in this manifest constitute a pass/fail judgment on sealed
evaluation data.
