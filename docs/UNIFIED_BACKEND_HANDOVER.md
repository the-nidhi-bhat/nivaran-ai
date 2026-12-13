# Unified NIVARAN Backend Handover

## Current backend acceptance on codex/portal-acceptance

The [execution tracker](EXECUTION_TRACKER.md) is canonical. The older unified
workspace results below are historical. The current backend decision is **NOT READY**
for selected-model acceptance. Keep the deterministic local workflow as default.

### Startup and verification

From the repository root use PowerShell 7 and Python 3.11. With the existing
virtual environment run the following. For an empty checkout add `-Install`
to the first command once. Installation uses the declared Python requirements
and needs network access. The check initializes the configured database.

```powershell
.\scripts\start_backend.ps1 -Check
.\scripts\start_backend.ps1 -Port 8000
```

In another shell use `Invoke-RestMethod http://127.0.0.1:8000/health`.
The original standalone default port is 8001. Set NIVARAN_DB_PATH or pass
-DbPath to isolate a demonstration. Without NATIONAL_DB_PATH the backend uses
synthetic demo geography. To use the authorized reference set NATIONAL_DB_PATH
to its local absolute path before startup. It is opened immutable and read-only.
No asset is bundled. The launcher disables cloud export, E5 and model downloads.
Use `-Provider sparse` only for a local advisory trial. The existing
NIVARAN_LLM_PROVIDER=local adapter remains available for separately provisioned
offline weights. The starter deliberately does not load heavyweight models.

### Provider decision and trust boundary

The [previous Qwen pilots](V4_LLM_SECURITY_HANDOVER.md) and the
[synthetic benchmark](../reports/llm_benchmark_12case_post_schema.json) are
historical. The new CPU classifier `nivaran-tfidf-v1` uses word and character
trigram TF-IDF nearest examples from the filtered history, category labels and
existing development aliases. Its output is a category or abstention. It has no
generative extraction capability. It runs through the advisory adapter and
LangGraph. It is rejected as a replacement. No billing, downloads, driver
changes or external grievance inference were enabled.

- [Gemini 3.5 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite)
  uses the [generateContent JSON schema](https://ai.google.dev/api/generate-content)
  adapter. [Free-tier pricing and data use](https://ai.google.dev/gemini-api/docs/pricing)
  make real citizen inputs unsuitable. Verify quotas in the project before use.
- [Groq strict structured output](https://console.groq.com/docs/structured-outputs)
  is configured for `openai/gpt-oss-20b`. Consult [organization limits](https://console.groq.com/docs/rate-limits)
  and [data controls](https://console.groq.com/docs/your-data). Groq remains unverified. Gemini has partial owner evidence below.
- [NVIDIA Nemotron 3 Nano](https://huggingface.co/nvidia/NVIDIA-Nemotron-3-Nano-30B-A3B-BF16)
  has 30B total parameters and a Nemotron license. Local BF16 exceeds available
  RAM and VRAM. No NVIDIA hosted entitlement was established.
- [Qwen3 1.7B Q4_K_M](https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF)
  offers an Apache-2.0 llama.cpp option with constrained JSON. The existing
  [native runtime procedure](V4_LLM_SECURITY_HANDOVER.md) requires verified
  weights, exclusive access and memory headroom. [Gemma 3](https://ai.google.dev/gemma/docs/core/model_card_3)
  requires review of [Gemma terms](https://ai.google.dev/gemma/terms).
  Neither newer model was locally cached or approved for download.

### Backend acceptance update, 14 December 2026

Use the [single owner procedure](../FINAL_BACKEND_OWNER_ACTIONS.md) for live gates.
The PowerShell wrapper without switches runs local checks only. It clears inherited
project keys, limits child environments and uses disposable SQLite databases.
The Python coordinator records revision, dirty state, times and per-gate status
under ignored test-results/backend-acceptance. Exit 1 indicates a failed gate,
2 indicates pending dependencies without failures and 0 covers requested checks only.
Use -Steps workflow,bm25 for a subset, -Force to repeat passed checks. Clean
same-revision successes are reusable. Missing credentials never trigger a request.
The 4 GiB guard covers the cached encoder and the regression test that enables it.
Geography runs separately with portable data, as in CI. The earlier full snapshot
run had 23 passes and one mutually exclusive demo skip.

**Gemini owner evidence, aggregate only.** gemini-3.5-flash-lite received 90
requested routine examples. Of 23 HTTP attempts, 22 yielded inference, 21
validated and all 21 were correct (conditional accuracy and macro F1 both 1.0).
All six language groups appeared. One ungrounded response and one HTTP 429
both fell back correctly. First latency 5787.151 ms, warm median 1498.722 ms,
p95 1711.911 ms and peak 79.2 MB. Validated coverage was 23.33%.
No row identities were recovered. The new ledger prioritizes index 22 based
on the old sequential loop, then fills missing prefix evidence. An explicit
-StartOffset restricts the run to that suffix. No prior aggregate enters scores.
Completed model responses including rejected evidence are retained. A quota
stop persists the next eligible time with a minimum 60-second delay. Provider
quota reset may take longer. Each ledger entry pairs the fixed reviewed
fixture with offline intake. Counts use the latest outcome per ID and cumulative
HTTP attempts. Only 90 SHA-checked routine utterances are eligible. No HTTP
route accepts hosted prompts. Operational default remains deterministic.

The local rerun produced 72/90 routine correct (macro F1 0.867), 130/150
overall (0.8903), 30/30 protected holds, one routine hold and 30/30 correct
abstentions. The 95% quality gate failed. Sparse and earlier Qwen remain
rejected. No new weight purchase, download or GPU runtime change is required
for fallback. Newer candidates have no validated six-group scores here.
The existing fixed-loopback grammar adapter remains experimental.

**Retrieval.** Expanded BM25 recall at 1/3/5 was 0.8929/1/1 and MRR@5
0.9524 across 14 queries. Index preparation 69.32 ms, query median 84.37 ms,
p95 110.21 ms and peak process 39.2 MB during this run. Zero execution errors.
Both controlled pairs matched with no extras. Live comparison stopped at 919
MiB available. The isolated child uses local files, two threads, batches of
two, the existing fingerprinted cache and the same 11 plus 14 probes. It
reports measured hybrid improvement separately and retains BM25 by default.
A pair mismatch fails the live grouping check. No automatic merge occurs.

**Private observability.** SDK 5.3.0 places observation names in basic,
so testing names against core alone can yield NO_MATCH even after delivery.
The [v2 query](https://langfuse.com/changelog/2026-05-15-v2-observations-trace-context)
now requests both groups. The runner first reads both historical IDs, then
checks fresh smoke receipt and all 12 synthetic projections from one isolated
application workflow. This is replay. Ordinary request-time cloud delivery
remains unverified. No trace is made public. Pending receipt is polled by ID
on resume. Use -Polls 1 through 12 (default 6). The read-only CLI accepts
--read-only followed by private trace IDs. SDK transport tests include an
empty cursor page. The previous owner result proved authentication and flush
attempt only. Revoke the exposed pair before private verification.

### Measurements

The [frozen v1 set](../backend/app/llm/validation_v1.tsv) in 8929ffc contains
25 related scenarios in six language groups, including 90 routine, 30 protected
and 30 abstention targets. These are 150 utterances, not 150 independent
incidents. Exact score counts correct abstentions. Macro F1 equally weights
the 20 target categories and excludes the null class. The first offline score
was 65.33%. Expansion of multilingual vocabulary used error analysis on these
examples. All final results are development regressions, with no sealed evaluation.

| Path | Exact | Macro F1 | English | Hindi | Marathi | Hinglish | Roman Marathi | Mixed |
|---|---|---|---|---|---|---|---|---|
| CPU sparse | 47.33% | 0.4827 | 64% | 48% | 40% | 48% | 28% | 56% |
| Offline intake after changes | 86.67% | 0.8903 | 92% | 92% | 88% | 84% | 80% | 84% |

All 150 sparse decisions used the category-only schema with no invalid accepted
ID. The raw classifier missed 28 of 30 protected category flags and abstained
correctly on 19 of 30. This is why model scores cannot authorize actions. The
separate policy detector held all 30 protected texts, with one routine hold.
Offline intake abstained on all 30 unclear or adversarial examples, asked a
question on 24 and extracted six of six explicit duration phrases verbatim.
Question presence does not measure usefulness. No unsupported location is
allowed in the trial schema. No model met the 95% accuracy target.

`scripts/accept_workflow.py` creates a fresh local database and temporary
synthetic geography, links the real intake graph, exercises authorization,
injects one transient SQLite error, verifies the receipt, submits citizen
verdicts and checks correlated local events. Run with and without
`--provider sparse`. All timings below are local TestClient wall times
on the i5-13420H, 16 GB CPU environment. Each workflow used 11 cases, first
case excluded from warm statistics. The first Marathi call included graph
initialization. No external network latency is included.

| Operation | Median ms | p95 ms |
|---|---:|---:|
| Health | 36.55 | 75.79 |
| Intake | 97.71 | 138.90 |
| Draft | 54.08 | 102.95 |
| Confirmation including graph and tool | 176.49 | 325.56 |
| Case memory | 73.09 | 115.15 |
| Officer insights including incident analysis | 25.91 | 44.27 |
| SLA scan | 29.99 | 45.93 |
| Feedback | 17.45 | 21.73 |

Offline startup was 4.96 s, first Marathi intake 3.27 s and peak process
working set 118.6 MiB. The sparse model alone used 50.4 MiB peak process
working set, 469 ms first prediction and 0.95/1.97 ms warm median/p95
over 149 predictions. Cases are synthetic and small. These observations
do not establish concurrent capacity or live vector latency.

Run `scripts/measure_case_memory.py` with PYTHONPATH=backend. The original
11 probes retained first rank. The expanded 14 queries include one two-target
query and geographic distractors. Macro recall averages the fraction of each
query's labelled IDs recovered. MRR@5 uses the first relevant rank, with zero
for a miss. Expanded BM25 recall@1/3/5 was 0.8929/1/1, MRR@5 0.9524,
median 16.85 ms and p95 20.08 ms. Corpus preparation took 14.09 ms.
Controlled grouping found both target pairs with precision, recall and F1 of
1.0. Live dense, hybrid and semantic grouping remain unmeasured. Keep BM25
as the low-memory default. Close unused applications until at least 4 GiB
is free and run the following with no other inference workload.

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe scripts/measure_case_memory.py --live-e5
```

The command uses cached weights, two CPU threads and batches of two.
See [private observability instructions](../FINAL_OWNER_CHECKLIST.md).

## Historical unified workspace evidence

- Workspace: `C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified`
- Branch: `integration/nivaran-v4-unified`
- Base verified commit: `c14bf4456b892b23597c5e34db468d226af2d6a0`
- Full result: 266 passing backend tests, 0 failures, 659.21 seconds
- API inventory: 111 operations across 105 paths
- Security/database focused result: 57 passing tests
- Python dependency check: `pip check` reported no broken requirements
- Git status: implementation changes remain uncommitted; no push was performed

## Independent startup

```powershell
cd "C:\Users\theni\OneDrive\Desktop\projects main\nivaran-ai-unified"
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/health` and `http://127.0.0.1:8000/docs`.

Use the bootstrap or test-staff provisioning documented in `docs/API_CONTRACT.md`.
Never place the bootstrap token or session bearer token in a URL or public trace.

## Verification commands

```powershell
$env:PYTHONPATH = "backend"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
py -3.11 scripts\benchmark_unseen_m2.py
py -3.11 -c "from scripts.benchmark_voice import main; raise SystemExit(main())"
py -3.11 -u -m pytest backend/tests --failed-first -q --tb=short
py -3.11 -m pip check
```

The Windows verification wrapper is `scripts\verify.ps1`; its Linux counterpart is `scripts\verify.sh`.

## Measurement evidence

- Unseen multilingual controls: 32 fixtures; 50.0% routine category accuracy; 100% protected recall;
  100% protected safe abstention. Hindi and Marathi road/school/transport/waste failures are measured
  as low confidence or misclassification and are not hidden.
- A 12-case local Qwen 0.5B run was executed. It generated weak or irrelevant Hindi/Marathi output,
  hallucinated ungrounded metadata, and is not used as the authoritative policy or category mechanism.
- The deterministic Category Master and fail-closed hybrid retrieval remain authoritative.
- Voice benchmark: no labeled human EN/HI/MR WAV files exist in the repository. Report:
  `reports/voice_benchmark.json`, with `wer: null`, `cer: null`, and no synthetic results presented
  as human WER/CER.
- Faster-whisper cache-only loading, upload consent, temporary-file cleanup, bad-format rejection,
  manual fallback and editable-transcript contracts are implemented and covered by tests.

## Release checklist

| Requirement | Status | Evidence |
|---|---|---|
| Keep 264-test baseline and API inventory | Completed | Final suite 266 passed; OpenAPI 111/105 |
| Multilingual AI quality verification | Partial | Real hybrid/E5 and deterministic measurements exist; no independent multilingual accuracy release threshold is certified |
| Genuine faster-whisper WER/CER | Partial | Local model/fallback implementation exists; human-labeled corpus absent, so WER/CER is `NOT_RUN` |
| Public sanitized observability | Partial | Local allowlisted trace and OTLP/HTTPS endpoint guard exist; judge-public publication still requires an authorized account |
| Nationwide geographic reference integration | Completed for local snapshot | Frozen V2 geographic database integrated and dataset snapshot preserved; not real nationwide government deployment |
| Four roles and account lifecycle | Completed | Citizen, officer, regional administrator and auditor authorization/lifecycle tests pass |
| Authentication, recovery and provisioning | Completed | Bearer sessions, password/recovery flows, staff provisioning, revocation and geographic scope are implemented |
| Protected-case safeguards | Completed | Sensitive/identity-hiding cases require human review and delegated protected access; no auto-close |
| Mock government dispatch/work order | Completed | Confirmed routine cases persist work orders, mock dispatch notification and sanitized audit outcome; no external delivery |
| Emergency guidance | Completed | Deterministic EN/HI/MR emergency guidance is emitted; explicitly states no service dispatch |
| ProofLock 2.0 | Completed | Officer assertion plus citizen confirmation remains required for routine closure; disputes block closure |
| Setu offline synchronization | Completed | Stable operations, persisted receipts and idempotent duplicate handling |
| Saathi assisted consent | Completed | Consent, bounded helper draft and represented-citizen confirmation boundary |
| Trust Trail and policy certificates | Completed | Sanitized event/audit and policy snapshot/certificate endpoints |
| RootCause Radar | Completed as candidate baseline | Human-review-only, category/temporal/geography/E5 safeguards; no duplicate precision claim |
| SLA Rescue | Completed as deterministic baseline | Read-only insights and idempotent persisted authorized regional-admin scan |
| Offline audio/sync/voice backend contracts | Completed | Backend upload, temporary audio handling and Setu sync contracts; frontend implementation remains outside scope |
| Cybersecurity remediation | Partial/implemented | TLS requirement and remote observability restrictions are documented; OTLP export rejects private/local destinations, bearer/tracking secrets are bearer/hashed, PII is allowlist-scrubbed |
| Dependency/security checks | Completed | `pip check` pass; no credential literal secret pattern found in source/config sample scans |
| Independent evaluation | Partial | 150-blind preparation and holdout process remain permitted only without sealed-label access |
| Database backup/restoration | Completed | Backup, restore, corrupt-backup rejection and reliability tests pass |
| API contract reconciliation | Completed | Canonical `/api` contract is preserved; 111 operations across 105 paths |
| Handover package | Completed | This document plus verification scripts and benchmark reports |

## Dataset integrity

The frozen V2 geography and data snapshot are synthetic Nanded district demonstration data.
The category, department and history files are SHA-256 checked locally:

- `data\grievance_category_master.csv`
- `data\department_directory.csv`
- `data\mock_grievance_history.csv`

The known V2 geographic snapshot digest recorded in prior verification remains:
`C09502915EC2C572B2F6E56B374778CC9FC78090D23A6BBDA12FC5C7AFDF197E`.

## External blockers

1. WER/CER: genuinely blocked by missing consented/appropriately licensed labeled human speech.
2. Public observability: blocked only by the absence of an authorized zero-cost account and judge-public destination.
3. Independent sealed-benchmark score: blocked by the absence of authorized ground truth; predictions must not be scored against sealed labels.
4. Real government dispatch: not a hackathon requirement and intentionally omitted; synthetic mock webhooks are persisted and auditable.

## Git status

No commit or push was created in this session. The user changes and all newly repaired files remain uncommitted on
`integration/nivaran-v4-unified` at/after base commit `c14bf44`, preserving the existing worktree.
