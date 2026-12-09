# Independent Phase B Evaluation Manifest

**Owner:** OpenCode, independent evaluator.
**Prepared by:** Copilot, integration owner.
**Status:** Prepared; no independent scoring has been performed here.

## Candidate identity

- PR #7 (`be6e177cb25ea4b984778b18c2884b5ef9f55a1d`) is the historical
  integration checkpoint. PR #8 and the final documentation/acceptance
  handovers are later repository states; none is a Phase B freeze by itself.
  The independent evaluator must select and record the exact final commit
  being evaluated.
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

- Latest genuine local Qwen 0.5B evidence: 12 calls; the improved prompt
  produced 2 structurally valid Category Master identifiers but 0 semantically
  correct categories. Deterministic classification matched 10/12 public
  controls. A `valid` identifier is schema/allow-list validation, not semantic
  category correctness. This result does not certify the local adapter's
  default Qwen2.5-1.5B-Instruct model.
- Separate 1.5B comparison: 12 genuine calls, 0 valid category identifiers,
  and 120.859 seconds subsequent median latency. This small local run is not an
  independent sealed evaluation.
- Model-free JSON Schema, intake and API regressions passed 82 tests. This is
  contract evidence, not model-quality evidence.
- Latest recorded public retrieval controls: BM25 Recall@1 0.917,
  Recall@3/5 1.000, MRR@5 1.000; dense E5 Recall@1/3/5 0.833 and MRR@5 0.833;
  hybrid Recall@1 0.917, Recall@3/5 1.000 and MRR@5 1.000. These small public
  controls are not independent incident-similarity evaluation.
- Genuine human-speech WER/CER, authorized Langfuse ingestion, public trace
  access and independent Phase B scores remain `blocked` pending their stated
  external prerequisites.

The benchmark values above are recorded in
[`reports/gate_verification_2026-12-08.json`](../reports/gate_verification_2026-12-08.json).
No value in this manifest constitutes a pass/fail judgment on sealed
evaluation data.

## Independent evaluator handoff

1. Obtain the sealed input and ground-truth bundle from the competition
   evaluator through an approved local transfer. Do not copy labels into the
   public repository or agent context.
2. Select an exact clean commit. Record `git rev-parse HEAD` and
   `git status --short` before starting.
3. Run public controls only with:
   ```powershell
   $env:PYTHONPATH="backend"
   $env:HF_HUB_OFFLINE="1"
   $env:TRANSFORMERS_OFFLINE="1"
   $env:NIVARAN_USE_E5="1"
   .\.venv-v4\Scripts\python.exe scripts\benchmark_intake_candidate.py
   .\.venv-v4\Scripts\python.exe scripts\benchmark_final_case_memory.py bm25
   .\.venv-v4\Scripts\python.exe scripts\benchmark_final_case_memory.py dense
   .\.venv-v4\Scripts\python.exe scripts\benchmark_final_case_memory.py hybrid
   ```
4. Run the evaluator-provided 150-case bundle outside the repository or in an
   evaluator-only directory. Do not tune prompts or thresholds against it.
5. Score model validity separately from deterministic policy correctness:
   - valid JSON/schema rate
   - valid Category Master identifier rate
   - category accuracy
   - abstention recall
   - protected-case recall
   - emergency/prompt-injection rejection
   - English/Hindi/Marathi per-language accuracy
   - median and p95 latency
6. Score retrieval separately:
   - Recall@1, Recall@3, Recall@5
   - MRR@5
   - negative-query rejection
   - protected-record exclusion
   - latency
7. Score incident similarity only through labeled geographic, category and
   temporal controls. Individual IDs must remain distinct. Never report
   correlation as proof of causation.
8. Submit a signed report outside Git containing exact commit, environment,
   denominator, command, counts and measured resource scope. The developer
   agent must not open or score sealed labels.

## Aggregate-only scorer and input contract

`evals/score_independent_predictions.py` is a local scorer for predictions
and labels that an independent evaluator already controls. It does **not**
execute a model, provide labels, or make an evaluation independent. Keep both
input and output files outside the repository. The command rejects paths inside
the repository and rejects unexpected free-text fields. Use anonymized
identifiers only; never include complaint descriptions, names, locations,
tokens, transcripts, or private evidence. The evaluator's local inference
collector validates each transient raw model response against the exact
candidate output schema, then discards it and passes only a boolean
`schema_valid` and parsed `candidate_category_id` to the scorer.

The machine-readable input contract is
[`evals/independent_evaluation.schema.json`](../evals/independent_evaluation.schema.json).
The scorer performs additional semantic validation:

- `classification`: expected and deterministic category IDs, parsed candidate
  category ID, evaluator-measured schema validity, genuine-call flag, latency,
  language, abstention expectation,
  and independently checked human-review policy outcome. Candidate output is
  checked against the exact structured schema in the clean candidate checkout
  before the raw output is discarded. Results separate output-schema validity,
  Category Master ID validity, semantic category accuracy, abstention,
  deterministic classification, human-review recall, language slices, and
  latency.
- `retrieval`: anonymized relevant/ranked IDs, expected negative-query
  rejection, whether protected material appeared, and latency. It reports
  Recall@1/3/5, MRR@5, negative rejection, protected exclusion, and latency.
- `incident_similarity`: pair labels, a bounded similarity score, and
  geography/category/time compatibility flags. It reports thresholded
  precision/recall/F1/accuracy and context-stratified accuracy. A similarity
  score is not evidence of causation or permission to merge complaints.

The scorer emits only aggregate counts and metrics; it does not emit record
IDs or candidate outputs. Use
[`evals/independent_result.template.json`](../evals/independent_result.template.json)
as a not-run handover template. Do not replace `not_run` with a result unless
the evaluator has run and verified it.

After obtaining an evaluator-owned prediction-and-label file outside the
repository and checking out the exact candidate commit:

```powershell
$evalDir = Join-Path $env:LOCALAPPDATA "nivaran-local\independent-eval"
$candidateCommit = (git rev-parse HEAD).Trim()
$python = ".\.venv\Scripts\python.exe"

& $python .\evals\score_independent_predictions.py `
    --task classification `
    --input (Join-Path $evalDir "classification.json") `
    --output (Join-Path $evalDir "classification.metrics.json") `
    --candidate-commit $candidateCommit `
    --model-id "record-the-exact-local-model-and-version"

& $python .\evals\score_independent_predictions.py `
    --task incident_similarity `
    --input (Join-Path $evalDir "incident-similarity.json") `
    --output (Join-Path $evalDir "incident-similarity.metrics.json") `
    --candidate-commit $candidateCommit `
    --model-id "record-the-exact-similarity-strategy-and-version"
```

For evaluator-controlled retrieval ranking, use `--task retrieval` with a
separate `retrieval.json` input and report path. The unit tests for the scorer
use tiny synthetic in-memory records and are not benchmark results.
