# Final owner checklist

This list contains the remaining actions that require owner authority,
consented human data, or evaluator-controlled materials. It does not claim
that any pending gate has passed.

## License and repository reporting

- [ ] Confirm the original-code/documentation rights holders, HackFusion terms,
  and third-party redistribution obligations. If authority is granted, replace
  the placeholder in [LICENSE_PROPOSAL.md](LICENSE_PROPOSAL.md), add the
  approved root `LICENSE`, and update the README badge and notices. Until then,
  keep the repository without a root license and do not call it MIT-licensed.
- [ ] Enable GitHub private vulnerability reporting or publish a verified,
  monitored secure contact. Also provide a private Code of Conduct reporting
  route; neither is currently established.
- [ ] Confirm the official HackFusion submission requirements and submit the
  approved presentation through the organizer's actual channel. This
  repository does not claim an official template, public deployment, or
  submission receipt.

## Private Langfuse ingestion and public synthetic trace

Create a dedicated project for synthetic demo events. Use the same private
PowerShell session for setup and the backend process. The initializer prompts
for both keys as secure input; never paste them into source control, chat,
screenshots, or a command line.

```powershell
$projectHost = Read-Host "HTTPS base URL shown in your dedicated Langfuse project"
.\scripts\Initialize-PrivateLangfuse.ps1 -ProjectBaseUrl $projectHost
$env:LANGFUSE_TRACE_PUBLIC = "0"
$env:NIVARAN_DB_PATH = Join-Path (Get-Location) "data\nivaran-dev.sqlite3"
$env:NIVARAN_LLM_PROVIDER = "none"
.\scripts\start_dev.ps1 -DbPath $env:NIVARAN_DB_PATH
```

In another local PowerShell window, send one synthetic application operation.
Verify receipt in the private project UI and inspect fields for the allowlist;
an SDK flush alone is not receipt evidence.

```powershell
$payload = @{
    description = "Synthetic observability smoke: a public tap is leaking."
    language = "en"
} | ConvertTo-Json
Invoke-RestMethod -Method Post `
    -Uri "http://127.0.0.1:8000/api/intake/draft" `
    -ContentType "application/json" -Body $payload | Out-Null
```

Only after private receipt is verified, emit the one explicitly synthetic
public smoke trace. In the Langfuse project, copy its public share link and
open it in a signed-out/private browser. Record a URL only after anonymous
access succeeds. Restore sharing to off immediately; never expose ordinary
application traces.

```powershell
$env:PYTHONPATH = "backend"
try {
    $env:LANGFUSE_TRACE_PUBLIC = "1"
    .\.venv\Scripts\python.exe scripts\emit_synthetic_observability_trace.py
} finally {
    $env:LANGFUSE_TRACE_PUBLIC = "0"
}
```

The script's `EXPORTED` result is a completed SDK flush, not proof of receipt
or anonymous access. Verify both in the project UI and a signed-out browser.

## Nine consented human voice recordings and WER/CER

The volunteer must explicitly consent. Record `en-01` through `en-03`,
`hi-01` through `hi-03`, and `mr-01` through `mr-03` using the exact
references in [HUMAN_VOICE_PROTOCOL.md](docs/HUMAN_VOICE_PROTOCOL.md). Keep
each audio/text pair on this machine and outside the repository. Do not send
audio or transcripts to a cloud transcription service, Langfuse, or chat.

```powershell
$pilotDir = Join-Path $env:LOCALAPPDATA "nivaran-local\voice-pilot"
New-Item -ItemType Directory -Force -Path $pilotDir | Out-Null
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
.\.venv\Scripts\python.exe scripts\benchmark_human_speech.py `
    --local-only `
    --recordings-dir $pilotDir `
    --output (Join-Path $pilotDir "metrics.json")
```

Do not report WER/CER until the script confirms actual local model calls and
all nine consented samples are present. Report the sample count and languages;
this pilot is not population-level accuracy.

## Evaluator-owned sealed model and incident-similarity results

The independent evaluator must control the sealed labels and candidate
predictions. Keep both outside the repository. Use anonymized IDs only; do not
include complaint text, transcripts, names, locations, tokens, or private
evidence. The evaluator's local inference collector must validate each
transient raw response against the exact output schema in the candidate
checkout, discard the raw response, and write only the validation boolean and
parsed category ID to the scorer input. The scorer applies strict field-level
checks aligned with
[`evals/independent_evaluation.schema.json`](evals/independent_evaluation.schema.json)
and writes aggregate metrics only. It does not load that JSON Schema, run a
model, or validate raw model output itself; evaluator ownership remains
essential.

After checking out the exact candidate commit in a clean clone, set the
external data directory and use the exact full SHA:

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

For evaluator-controlled retrieval ranking, use the same schema with
`--task retrieval`, an external `retrieval.json` input, and a distinct
aggregate report path. Do not tune against sealed labels. The public development
commands in the evaluation manifest remain development controls and must not
be presented as independent results.

## Human review still required

- [ ] Have fluent Hindi and Marathi reviewers confirm the meaning, terminology,
  and completeness of the interface translations; matching locale keys alone
  does not establish translation quality.
- [ ] Have people with assistive-technology experience review keyboard,
  screen-reader, zoom, and mobile flows. Automated axe results are only a
  smoke test, not WCAG conformance.
- [ ] If an authorized public deployment is later arranged, verify the live
  owner, data policy, and private reporting route before adding its URL to the
  README. No public deployment is currently claimed.
