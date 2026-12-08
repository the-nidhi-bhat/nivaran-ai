# Final AI execution ledger

Base 42d2b15a8eaeac4e1f78bfbdcab45ade3526ac93 on integration/v4-release-candidate. Git confirmed both 4d20eba95b043921473a343c5cf99d363d11e163 and a79534dced05c6a76c27a9ab2e029bf601a36339 are ancestors. Work is isolated on feature/v4-final-ai.

## Intake and model preparation

The Q4_K_M file completed its range-resumed transfer at 1,117,320,736 bytes. SHA-256 matched 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. Both model metadata and LICENSE at Qwen/Qwen2.5-1.5B-Instruct-GGUF revision 91cad51170dc346986eccefdc2dd33a9da36ead9 specify Apache License 2.0. The existing pinned llama.cpp Vulkan b13024 archive and executable are recorded in V4_LLM_SECURITY_HANDOVER.md. No legacy Python GPU packages are needed by the native transport.

The first integrated-checkpoint hardware check returned 624,952 KiB available RAM, 5,757 MiB free VRAM and 0% GPU utilization. The operator requires confirmed exclusive access and at least 4 GiB available RAM immediately before loading. CPU-only tests do not demonstrate Qwen invocation.

The old Marathi-English control stated only that garbage was present. The Category Master distinguishes missed collection from open dumping. Before editing, one of two fresh missed-collection controls was misclassified, both dumping controls were correct, an ambiguous waste control received an unsupported dumping suggestion, and a mixed electrical-hazard control retained protection. The amended intake path uses collection/dumping evidence, otherwise asks for clarification in the supplied language. The original benchmark labels are preserved. Six fresh development regressions passed, including the protected case. Indic BM25 tokens now retain combining marks. Together with two existing RootCause Radar gating tests, the focused run passed 9 tests in 3.43 seconds. Incident gating tests used controlled scores, not live multilingual embeddings.

## Old provisioner account rotation

The old distributed provisioner used one published password for four roles. In a disposable synthetic database all four roles were exercised with a generated stand-in for that password. For each role, two bearer sessions were opened, an authenticated POST /api/auth/password changed the credential, GET /api/auth/me returned 401 for both old sessions, the old password returned 401 at login and the replacement returned 200. No existing operator account was changed.

For affected real demo instances, the authorized operator should restrict access to the local instance, identify the four accounts, and use each account's authenticated password-change flow with its current password and a distinct private replacement of 12–128 characters. The rotation transaction revokes all sessions, removes its recovery code and records PASSWORD_CHANGED. Verify the old session and login failures for each account. Independently verify the account owner before restoring access if a credential has already been changed. Enroll new recovery codes privately after rotation and update the corresponding NIVARAN_DEMO_*_PASSWORD values outside Git. Re-running provisioning alone does not rotate an existing credential.

## Case memory and geographic grounding

Six fresh queries were written against six public, nonprotected historical passages. Relevance includes other IDs with identical passage text. Three unrelated queries tested abstention. Public corpus construction excluded 127 protected records. Before query-side expansion and lexical evidence checks, BM25 Recall@1/3/5 was 0.750/1.000/1.000, MRR@5 was 0.917, and two of three unrelated queries were rejected. After the change, scores were 0.917/1.000/1.000, MRR@5 was 1.000 and all three were rejected. Median ranking latency was 26.79 ms before and 20.55 ms after in single short runs. These timings do not establish a speedup. Geographic names provide strong lexical cues in these controls. They do not establish global multilingual performance.

Production ranking still uses the original E5 query/passage prefixes, normalized embeddings and reciprocal rank fusion when E5 is available. Compare the three strategies using scripts/benchmark_final_case_memory.py with argument bm25, dense or hybrid. The latter two require a separate authorized heavy-model window. No change was made to the BM25 threshold.

Incident scoring previously fell back to subdistrict compatibility even when both cases identified different localities. Distinct known localities now fail the geography check. The graph also previously supplied Nanded to the local model when public intake omitted a location. It now receives an empty location and the draft retains the missing-field prompt. The custody of complaint records and review workflows did not change.

Verification: retrieval and incident CPU regressions 20 passed, 3 skipped, 1 deselected in 20.72 s. Two focused graph/location regressions passed in 7.17 s. An earlier E5-disabled command included the real index-loading test; it raised ModelUnavailable as configured (44 passed, 3 skipped, 1 failed). The live index-loading test remains outstanding. Last available RAM was 1,836,436 KiB, below the agreed gate.

## Manifest for the next authorized inference window

Verified AI source commit be6abd934237065337215b104625b2f281ee675f. The changes touch backend/app/main.py, insights.py, intake/service.py and retrieval/query.py, their focused tests, this ledger and scripts/benchmark_final_case_memory.py. Coordinate overlapping main.py and incident-analysis edits with Copilot before integration. The preceding CPU fallback remains available at the integrated base.

The 12 existing intake controls were rerun with provider none and E5 off through POST /api/intake/draft. Under the original labels, 10/12 matched, compared with the earlier 11/12. Both misses now abstain on waste accumulation without an explicit missed pickup or dumping action. Both out-of-scope/underspecified cases abstained and all three protected disclosures were flagged. By group, English 4/4, Hindi 2/2, Marathi 2/2, Romanized Hindi 1/1, Romanized Marathi 0/1, Hindi-English 1/1, Marathi-English 0/1. First request 3,093 ms and subsequent median 109 ms. These figures are lexical endpoint measurements. The changed policy favors clarification on underspecified waste complaints; it does not improve this benchmark's raw category agreement.

Native executable version-only check returned 1.1.1-dev, build 13024, commit 2ed8d0971, Windows x86_64. Its SHA-256 matched the pinned executable. Final readiness check: 1,976,896 KiB available system RAM (1.89 GiB), 5,820 MiB free VRAM, 0% GPU utilization. Exclusive access has not been confirmed. No inference process was started. The full Q4_K_M checksum now supersedes the partial-transfer statement in the prior CPU handover. Use the native startup instructions in docs/V4_LLM_SECURITY_HANDOVER.md with that file, the audited CPU interpreter, NIVARAN_LLM_MODEL=nivaran-qwen15-q4km, one slot, context 2048, temperature zero, 256 output tokens, 60-second client timeout, and cache disabled.

Prompt implementation Git blob 347ea79f5822177227e5ad081263e0e06399e0ba. Category Master SHA-256 ac74d7cf079cba9f1d4d668151be216285b42eac82a6e021c1fd0c6404e74c94. Windows CPU constraints SHA-256 fe86e2bb043792cbc5db7cb6e1cd2d70e196893aeb8491c5c4978a81ac2021ab. The prior CPU audit and native-source OSV check are checkpoint evidence; neither certifies the Vulkan binary or its libraries.

After both hardware gates clear, verify the private server and run scripts/benchmark_intake_candidate.py through the same Python interpreter used for the API. Capture model identity, actual calls, generated structured fields, invalid/fallback counts, first and warm latency, runtime process working-set peaks and sampled GPU memory including its idle baseline. Run dense and hybrid retrieval on the same document controls in a separate E5 window. Independent Phase B and final integrated security review require Copilot's exact subsequent combined commit.

## Live Qwen intake run

At source 98e599839319b3f068dd8e67c1334b1810907bf2, the verified native runtime served the existing GGUF via the authenticated loopback adapter. Copilot released the window. Immediately before load, available RAM was 5,486,508 KiB, GPU memory use was 0 MiB and the worker scan was empty. Server readiness took 22,392 ms. An unauthenticated completion request received HTTP 401. The isolated CPU interpreter was reconstructed from installed packages and cached wheels after the temporary environment disappeared.

The 12 synthetic controls in scripts/benchmark_intake_candidate.py exercised POST /api/intake/draft with LangGraph and lexical retrieval. See FINAL_AI_QWEN_DEVELOPMENT.json for all filtered advisory fields, grounder decisions, errors and endpoint latencies. Eleven requests returned nonempty genuine structured advisories. The cold English pothole request timed out and used deterministic fallback at 72,672 ms. Median subsequent endpoint time was 2,718 ms. Native server peak working set was 2,208,923,648 bytes; sampled whole-device VRAM reached 1,094 MiB during client execution. These are different measurement scopes. The server was stopped after the run.

Authoritative category agreement remained 10/12. The two ambiguous waste reports still abstained and all three mixed protected disclosures retained protected handling. Qwen produced no validated category ID in eleven successful advisories. Five contained clarifying questions; neither ambiguous waste advisory asked which waste service was needed. Seven summaries were dropped by grounding. Of four retained summaries, one mistranslated a pothole as a blocked road. Two retained location hints were generic Marathi words. Nine advisories assigned CRITICAL, including routine complaints. Keep the deterministic policy authoritative and the CPU fallback as the release configuration. This is development evidence, not held-out acceptance.

## Copilot takeover recovery on 6 December 2026

Recovered worktree: `C:\Users\theni\.codex\worktrees\v4-final-ai\nivaran-ai`.
Actual branch and tip: `feature/v4-final-ai` at `0e62e68`.
Preserved checkpoint ancestry includes `98e599839319b3f068dd8e67c1334b1810907bf2`,
`be6abd934237065337215b104625b2f281ee675f` and the latest genuine-Qwen commit.

No active llama-server, Qwen, E5 or Whisper process was found. `nvidia-smi`
reported 0 MiB GPU memory use, 0% GPU utilization and no project-owned compute
application. The latest recovered temporary directory was
`%TEMP%\nivaran-live-ccdc2768-30c4-4190-8b81-f7950164b54f`. It contains a
sanitized `results.json`, `server.log`, `bench.log`, synthetic SQLite evidence
and the private loopback evidence directory; secret-bearing headers and private
records were not copied or printed.

Recovered benchmark facts:

- 12 synthetic application requests were attempted.
- 11 requests reached genuine native inference and returned nonempty structured
  advisories.
- 1 request reached deterministic fallback after a cold-request timeout.
- 11/12 advisories were structurally generated by the native model; 0/11
  contained a validated category identifier.
- Native server authentication rejected an unauthenticated completion request
  with HTTP 401.
- Authoritative category agreement remained 10/12.
- 3/3 mixed protected disclosures retained human-review handling.
- The cold endpoint request took 72,672 ms; the subsequent median was 2,718 ms.
- Recovered native peak working set was 2,208,923,648 bytes and sampled
  whole-device VRAM reached 1,094 MiB during client execution.

The model, runtime and audited Python environment remain on disk and their
checksums matched the handover values. The runtime executable is 10,240 bytes;
the model is 1,117,320,736 bytes with SHA-256
`6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`.
At takeover, 2.64 GiB of system RAM was available, so no Qwen or E5 workload was
started. This preserves the mandatory 4 GiB available-RAM gate.

Fresh recovery verification:

- BM25: Recall@1 0.917, Recall@3 1.000, Recall@5 1.000, MRR@5 1.000,
  negative rejection 3/3, protected exclusions 127, median query 28.58 ms.
- Focused AI/policy suite: 122 tests passed in 63.94 s.

This run did not perform dense or hybrid E5 evaluation and did not access sealed
labels. Dense and hybrid remain blocked behind a separate authorized E5 window
with at least 4 GiB available RAM.

## Copilot final local verification on 6 December 2026

The external geographic handoff database was located and verified with SHA-256
`c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`.
With `NATIONAL_DB_PATH` set to that read-only asset, the complete backend suite
passed 308 tests in 1,011.49 seconds.

The frontend had no installed dependencies, so `npm ci` restored the lockfile
versions and `npm run build` completed successfully with Next.js 15.5.29.
The production build generated all 17 static pages. `npm ci` reported two
dependency vulnerabilities (one moderate and one high); no forced dependency
upgrade was performed.

## Structured-category diagnosis and model-free correction — 7 December 2026

The recovered application benchmark contains 12 intake requests: 11 returned
genuine nonempty model advisories, one timed out into fallback. The native log
shows 12 completion tasks launched, one canceled, plus the separate rejected
unauthenticated request. It records no raw completion bodies. The 11 accepted
results are valid enough to yield validated advisory fields: detected language
appears in 11/11, retained summaries in 4/11, clarification questions in 5/11,
and location hints in 4/11. These are application-level surviving fields, not
proof that every extracted fact was correct.

The completed native tasks report `truncated=0`; the timed-out task was
canceled, so its completion status is not established. The prior client used
`response_format: {"type":"json_object"}`. This required JSON syntax, not the
presence or validity of `category_id`. The prompt asked for an ID or null, and
the validator silently omitted absent, null, wrong-type or non-Category-Master
IDs. Because no raw completion was retained, the evidence cannot distinguish
those cases or rule out an alternate field name. It does establish that there
were no validated model category IDs. Non-category JSON parsing worked for all
11 accepted advisories, so malformed JSON or a wholly incompatible chat
template is not supported as the primary explanation. A field-level prompt or
model capability issue remains possible. The deterministic category suggestion
in the benchmark came from the existing deterministic intake pipeline and is
not Qwen classification evidence.

The pinned llama.cpp b13024 `tools/server/README.md` documents `response_format`
JSON Schema as grammar-constrained generation and accepts the OpenAI wrapper
used here. Its schema-to-grammar tests cover enum values including `null`,
nullable types, required properties and `additionalProperties: false`.
The native adapter now requires `category_id`, constrains it to the sorted IDs
loaded from Category Master plus explicit `null`, and disallows unknown
properties. Other known extraction properties remain optional. Server-side
Category Master validation remains in place. Safe `category_output_status`
telemetry reports only `valid`, `abstained`, `missing`, `invalid_identifier`,
`invalid_type`, or `invalid_json`; raw invalid values are not logged or returned.
This schema improves output validity but cannot guarantee the semantic category
is correct.

Focused model-free adapter, intake and API regressions passed: 82 tests in
168.87 seconds. The schema-constrained genuine Qwen run is still outstanding;
do not claim a model quality improvement until it runs with exclusive access
and at least 4 GiB available system RAM.

At the final resource check, 3.49 GiB system RAM was available, the GPU was
idle with 6,001 MiB free, and no competing project inference process existed.
The RAM gate therefore remains blocked. After it clears and exclusive use is
confirmed, use the existing audited Python, verified GGUF and b13024 runtime;
do not download or rebuild them. In PowerShell from the repository root:

```powershell
$python = "$env:TEMP\nivaran-v4-audit-8e60394\Scripts\python.exe"
if ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 4194304) { throw 'Insufficient available RAM' }
$env:NIVARAN_LLAMA_SERVER_KEY = (& $python -c 'import secrets; print(secrets.token_hex(32))')
$env:LLAMA_API_KEY = $env:NIVARAN_LLAMA_SERVER_KEY
$env:NIVARAN_LLM_RUNTIME = 'llama_cpp'
$env:NIVARAN_LLM_PROVIDER = 'local'
$env:NIVARAN_LLM_MODEL = 'nivaran-qwen15-q4km'
$env:NIVARAN_LLM_MAX_TOKENS = '256'
$env:NIVARAN_LLM_TIMEOUT = '60'
$env:NIVARAN_LLM_CACHE = '0'
$server = Start-Process "$env:LOCALAPPDATA\nivaran-local\llama-b13024\runtime\llama-server.exe" -ArgumentList @('-m', "$env:LOCALAPPDATA\nivaran-local\models\qwen2.5-1.5b-instruct-q4_k_m.gguf", '--alias', $env:NIVARAN_LLM_MODEL, '--host', '127.0.0.1', '--port', '12947', '-c', '2048', '-np', '1', '-ngl', '99') -PassThru -WindowStyle Hidden
# Verify server readiness and unauthenticated rejection without printing credentials.
$env:NIVARAN_USE_E5 = '0'
& $python scripts\benchmark_intake_candidate.py
Stop-Process -Id $server.Id
```

Only after the server process has exited, and in a separate resource window,
recheck the 4 GiB gate and run the same public development retrieval controls:

```powershell
$env:NIVARAN_USE_E5 = '1'
$env:NIVARAN_EMBED_MODEL_REVISION = '614241f622f53c4eeff9890bdc4f31cfecc418b3'
$env:HF_HUB_OFFLINE = '1'
& $python scripts\benchmark_final_case_memory.py bm25
& $python scripts\benchmark_final_case_memory.py dense
& $python scripts\benchmark_final_case_memory.py hybrid
```

Record each command's measured results and actual E5 retrieval mode before
selecting a configuration. These commands do not access sealed evaluation data.

## Final candidate delivery checkpoint — 7 December 2026

The source branch remained `feature/v4-final-ai` at `29c17b65f7d79bcd229b02dffee6ca3f4dd6f64a` while delivery verification was run. No source was merged from the separate QA branch.

The QA worktree's 34 Playwright tests ran against the candidate's Next.js development frontend and FastAPI backend using a fresh synthetic SQLite database, generated local test credentials, `E2E_BASE_URL=http://127.0.0.1:3000`, `BACKEND_URL=http://127.0.0.1:8001`, one worker, and a 60-second timeout. Result: 5 passed, 23 failed, 6 skipped in 24.0 minutes. Failures included timeouts waiting for expected UI/API responses, controls and page loads. The production-only Setu case was skipped. This is not a completed 41-view acceptance pass. The test servers were stopped after the run and ports 8001, 3000 and 5174 were verified clear.

The standalone package builder was run with the audited Python 3.11 environment. Generated OpenAPI contained 105 paths. The verified archive omitted the entire `evals/` tree, SQLite/database/log artifacts and non-example environment files. The persistent delivery artifact is `nivaran-backend-final.zip`; its exact size is supplied with the artifact handoff and it is not checked into Git.

AI measurements did not change: the historical pre-schema Qwen run still has 11 genuine nonempty calls and zero validated category IDs; the corrected schema has only model-free verification. Dense E5 and hybrid retrieval were not run because the last recorded available RAM was 3.49 GiB, below the required 4 GiB gate. No new heavy inference was started. No sealed evaluation material was accessed.
