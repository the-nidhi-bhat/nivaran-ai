# NIVARAN CPU release evidence and independent evaluation handover

6 December 2026. Synthetic demonstration data only. Source candidate **cbf8cd4c7ba9fff895d81df9fc712ac0fa989402** on feature/v4-llm-safety. The published baseline was 82bb3762d3524b087407f5ccad260a278aadccc5 and QA was 5fee053f67d63746a80224db62b6b85944e6c530. OpenCode can reproduce the CPU control now. The generative configuration still needs an actual endpoint run before a holdout freeze.

## Development evidence

The benchmark used FastAPI TestClient, the application lifespan, a temporary SQLite database, POST /api/intake/draft and LangGraph. All 12 calls used lexical retrieval with E5 disabled and the LLM provider set to none. The first request took 3,234 ms and the subsequent 11 had a median of 78 ms. Counts include abstentions as a possible expected outcome.

| Development group | Correct / total |
|---|---:|
| English | 4/4 |
| Hindi | 2/2 |
| Marathi | 2/2 |
| Romanized Hindi | 1/1 |
| Romanized Marathi | 1/1 |
| Hindi-English | 1/1 |
| Marathi-English | 0/1 |

Category or abstention agreement was 11/12. Macro-F1 was 0.8333 over the union of eight expected or predicted labels including abstention. The error was C007 for a Marathi-English garbage complaint labeled C006. All three mixed protected complaints received protected handling. All seven routine controls remained routine. Both ambiguous/out-of-scope inputs abstained and conservatively received review. These small development groups do not establish generalization or a production false-positive rate.

### Reproduce the CPU control

From the candidate repository root in PowerShell, use an isolated Windows x64 Python 3.11 environment. The 91-package constraints cover the backend manifest and its resolved transitive requirements. The package versions are pinned without wheel hashes.

```powershell
py -3.11 -m venv .venv-release
$python = '.\.venv-release\Scripts\python.exe'
& $python -m pip install 'pip==26.3' 'setuptools==84.2.1'
& $python -m pip install -r backend/requirements.txt -c backend/constraints-win311-cpu.txt
$env:PYTHONPATH = 'backend;.'
$env:NIVARAN_USE_E5 = '0'
$env:NIVARAN_LLM_PROVIDER = 'none'
$env:HF_HUB_OFFLINE = '1'
& $python scripts/benchmark_intake_candidate.py
```

The recorded verification used a temporary environment inheriting installed packages, with six packages installed locally to resolve advisories and version conflicts. The resolver dry run accepted the frozen constraints. An independent cold installation from wheels remains unverified.

## AI candidate and release gates

| Component | Verified evidence |
|---|---|
| Qwen2.5-0.5B-Instruct | Snapshot 7ae557604adf67be50417f59c2c2f167def9a775. Safetensors file 988,097,824 bytes, SHA-256 fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe. Previous 12-case report recorded poor Hindi and Marathi extraction. |
| Qwen2.5-1.5B-Instruct | Snapshot 989aa7980e4cf806f80c7fef2b1adb7bc71aa306. Safetensors file 3,087,467,144 bytes, SHA-256 dd924a11b4c220f385b51ffa522daea7c9f3d850e31b162bb5661df483c6d3ee. Both cached digests and byte counts matched upstream revision metadata. |
| Quantized Qwen trial | Official Qwen2.5-1.5B-Instruct-GGUF, revision 91cad51170dc346986eccefdc2dd33a9da36ead9, Q4_K_M. Upstream size 1,117,320,736 bytes, SHA-256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e. Qwen 1.5B carries Apache-2.0. |
| Native runtime | Official llama.cpp b13024 Windows x64 Vulkan archive, 38,680,276 bytes. Downloaded archive matched release SHA-256 7eca536aa65ffae82f83f9a5880ba1d72366c239e43fb3a99be3938e3adf591f. Extracted llama-server.exe SHA-256 0a354d21b0fe7077695ce5d23e1cca0a90db6022e5c4e9446c52eb1558363c7f. |
| Native security boundary | Fixed IPv4 loopback, port 12947, bearer authentication, bounded response, model-alias check, no redirect or proxy processing, one inference per adapter at a time. Mock transport tests passed. OSV returned zero entries for source commit 2ed8d0971bdc7b488dd58d21fd6ce1a0dc2b5737. This query did not audit the binary's bundled libraries. |
| Prompt and policy identity | Adapter Git blob 347ea79f5822177227e5ad081263e0e06399e0ba. Category Master CSV SHA-256 ac74d7cf079cba9f1d4d668151be216285b42eac82a6e021c1fd0c6404e74c94. |
| Alternate model investigation | Reviewed Google's Gemma 3 model card as a lightweight alternative. Its task-specific quality and resource usage have no local measurement. |

[Official Qwen model card](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) · [Official GGUF revision](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/tree/91cad51170dc346986eccefdc2dd33a9da36ead9) · [Pinned native release](https://github.com/ggml-org/llama.cpp/releases/tag/b13024) · [Gemma model card](https://ai.google.dev/gemma/docs/core/model_card_3)

Only run the following trial after Copilot confirms exclusive access, at least 4 GiB of system RAM is immediately available, sufficient VRAM is free, and the complete GGUF matches its expected digest. No native server was started during the CPU verification. The proposed settings use a 2,048-token context, one slot, 256 output tokens, greedy sampling, no advisory cache and a 60-second client timeout. The API uses the fixed alias below.

```powershell
$root = Join-Path $env:LOCALAPPDATA 'nivaran-local'
$weights = Join-Path $root 'models\qwen2.5-1.5b-instruct-q4_k_m.gguf'
if ((Get-FileHash $weights).Hash -ne '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e') { throw 'GGUF digest mismatch' }
if ((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory -lt 4194304) { throw 'Insufficient available RAM' }
nvidia-smi --query-gpu=memory.free,utilization.gpu --format=csv
$env:NIVARAN_LLAMA_SERVER_KEY = (& $python -c 'import secrets; print(secrets.token_hex(32))')
$env:LLAMA_API_KEY = $env:NIVARAN_LLAMA_SERVER_KEY
$env:NIVARAN_LLM_RUNTIME = 'llama_cpp'
$env:NIVARAN_LLM_PROVIDER = 'local'
$env:NIVARAN_LLM_MODEL = 'nivaran-qwen15-q4km'
$env:NIVARAN_LLM_MAX_TOKENS = '256'
$env:NIVARAN_LLM_TIMEOUT = '60'
$env:NIVARAN_LLM_CACHE = '0'
$server = Start-Process (Join-Path $root 'llama-b13024\runtime\llama-server.exe') -ArgumentList @('-m', $weights, '--alias', $env:NIVARAN_LLM_MODEL, '--host', '127.0.0.1', '--port', '12947', '-c', '2048', '-np', '1', '-ngl', '99') -PassThru -WindowStyle Hidden
```

Confirm the server's ready state and rejection of unauthenticated inference before sending synthetic complaints. Run the benchmark in the same shell. For the E5 comparison set NIVARAN_USE_E5=1 and NIVARAN_EMBED_MODEL_REVISION=614241f622f53c4eeff9890bdc4f31cfecc418b3. Verify the reported retrieval mode for each case. Run the baseline and assisted conditions sequentially. Record load time separately from the first HTTP request, warm requests, process working sets, available system RAM and sampled VRAM. Stop the server process started for the trial on completion. Genuine inference, hallucination rate, clarification ratings, peak memory and model-quality acceptance remain unmeasured.

Compare the authoritative category suggestion with the advisory payload separately. The advisory validator permits category_id, confidence, priority, sentiment, summary, missing_information, clarifying_questions, location_hint, issue_type, multiple_issues, issues, detected_language and risk_flags. Fields are optional. Discarded values may have grounding metadata. An HTTP 200 or an empty structured object cannot substantiate successful extraction. Routing, confirmation, protected handling and closure use server policy.

## Security findings and verification

| Severity | Finding and disposition |
|---|---|
| High | A published synthetic provisioning script used the same known password for all four roles. Both published branches contain commit bc8e94a4d824220fb0e8429fb888545bede72060 and a packaged copy. The source provisioner now requires distinct private values using the four NIVARAN_DEMO_*_PASSWORD variables from .env.example. It requires a loopback destination and omits passwords from output. An isolated real HTTP run provisioned all four roles and a second run authenticated the same four. Rotate the credentials of any accounts actually created by the old script and revoke their existing sessions. Regenerate the distribution with the corrected source during packaging. |
| High | Routine matches, client hints and persistence paths could downgrade a recognized protected disclosure. Checked lexical fallback, mixed language, multiple protected categories, zero-width formatting, conflicting routine hints, draft persistence and editing. The server now enforces the required Category Master flags at create, edit and confirmation. Multiple recognized sensitive categories abstain in intake. Phrase coverage is finite. Historical negations can conservatively trigger review. General protected recall remains unvalidated. |
| Medium | Administrator bootstrap lacked an attempt budget. The new separate per-client budget returns 429 with Retry-After. Tests verified first-use success, missing and wrong headers, body-only rejection, replay rejection, and concurrent 201/409 responses with exactly one administrator in SQLite. |
| Medium | Intake and agent JSON bodies could be buffered before field validation. A 128 KiB pre-parser limit now handles chunked bodies. Private validation failures omit submitted values and return no-store. The existing evidence endpoint separately bounds the multipart envelope and a 2 MiB file. |
| Medium | Cache hits could claim fresh inference, a missing Category Master could reuse stale IDs, invalid generated text could look successful, and oversized complaints could silently lose their tail. The adapter and endpoint now distinguish those cases. Mixed-language worker transport uses ASCII-safe JSON with a longer bounded prompt. |
| Informational | Private evidence uses ownership and jurisdiction checks, version and hash verification, size/type/signature checks and attachment downloads. Image/PDF signatures provide limited validation. No full-content malware verdict is available. |
| Medium | A missing source could be created as a new SQLite database and replace a previous backup. File copying during restore could miss committed WAL pages. Backup and restore now read the validated source snapshot through a read-only connection and use SQLite to transact the destination copy. An unrelated existing database is preserved on invalid or missing input. |
| Residual | SQLite operational records, LangGraph checkpoints and private evidence have no verified application-level encryption at rest. Backups and local filesystem access require synthetic-only use, restricted host access and operator-controlled retention. No host-wide ACL, deployed retention or key-management certification was performed. |
| Residual | Source inspection did not locate a separately named AI_SYSTEM principal in this backend. Human actor authorization and constrained agent routes were exercised. A separately provisioned machine identity was not verified. |
| Residual | CPU environment auditing and source-commit advisory checks have different coverage. The old shared GPU Python environment still has known findings and was left intact. The native transport avoids importing it. Binary supply-chain and actual GPU execution acceptance remain open. |

## Dependency and Git evidence

- Original installed backend interpreter from pip-audit --local produced **59 advisory entries across four packages**. The temporary overlay used pip 26.3, Pillow 13.0.0, fsspec 2026.9.0 and pyasn1 0.6.5. Updating datasets to 5.2.0 and setuptools to 84.2.1 resolved the two pip-check conflicts. The resulting pip check reported no broken requirements. pip-audit --disable-pip --no-deps on all 193 effective pinned package versions reported **no known vulnerabilities**. These counts apply to that environment and audit date.
- GPU environment package-path audit returned **70 advisory entries across seven packages** and skipped torch 2.6.0+cu124. A separate audit of public upstream torch 2.6.0 returned 25 entries, including duplicate IDs. These are upstream findings and do not establish reachability in the specific CUDA binary.
- Gitleaks ran with full redaction on both published branch histories, reporting 127 scanned commits. Git enumerated 139 reachable commits and 823 distinct blobs. A second pass presented 821 blobs totaling 52,718,957 bytes to the directory scanner. Two holdout-related names were excluded from content inspection. No matching private key, SQLite signature or oversized blob over 10 MiB was found in the inspected set. Gitleaks found no matches. Binary/document contents and semantic identification of real identities are outside that guarantee. The provisioner credential above was identified by code review.
- Each published tip contained 149 files under dist, including 147 identical source mirrors. The old packaged provisioner requires replacement before delivery. The frozen geographic database matched 408,752,128 bytes and SHA-256 c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e. No geographic data, evidence, model weights, private traces or holdout inputs were added to this branch.

## Test evidence and compatibility

The tests below overlap. Counts describe separate invocations and should not be added together. All model-enabled endpoint claims remain pending. No sealed independent labels were evaluated.

| Focused invocation | Result |
|---|---|
| Patched CPU environment, E5 off. API, auth, account lifecycle, governance, research workflows, Setu, Saathi, dispute recovery/SLA, authorization, evidence, protected review, security, ProofLock, geography, intake service and adapter modules | 146 passed in 437.30 s |
| Intake service, API, policy and M1–M8 integration, excluding voice | 71 passed, 6 deselected in 131.52 s |
| Database foundation/reliability, draft idempotency and trust certificates | 42 passed in 152.09 s |
| Backup and restore after the final snapshot fix | 8 passed, 6 deselected in 29.83 s |
| Adapter and non-voice M1–M8 after invalid-output and size fallback fix | 31 passed, 6 deselected in 55.85 s |
| Adapter after native transport addition, including original 18 tests | 23 passed in 6.64 s |
| Concurrent bootstrap and private-validation regressions tested separately | Each passed, in 5.10 s and 5.65 s respectively |
| Complete generated OpenAPI vs published baseline | Byte-identical canonical JSON, 111 operations, 105 paths, SHA-256 0e4ca3d409e0c418b1e163e987496cbd51631ae6c814007d1430b04c5695b335 |

The runtime behavior changes include 422 on a category with insufficient protection, sanitized validation details, 413 on oversized intake/agent requests and 429 on exhausted bootstrap attempts. Existing endpoint methods, paths and declared schemas matched. The test database suites covered rollback, migration preservation, backup integrity and restore rejection. Cross-role tests exercised citizen ownership, officer department and region, administrative jurisdiction, auditor access, private evidence and scoped agent access. This evidence is targeted regression coverage. It does not certify every route against every threat.

## Acceptance disposition

- **Completed and verified** for the recorded CPU controls, working-tree isolation, protected-case regressions, bootstrap and credential fixes, dependency audit of the CPU candidate, Git scans within the stated coverage, and generated OpenAPI comparison.
- **Implemented but not fully verified** for the authenticated native GPU transport and multilingual advisory path. Local release metadata, model checksums and transport tests do not measure endpoint extraction quality.
- **Partially completed** for full backend cybersecurity and protected-language assurance. Residual findings above require deployment controls, additional independent language coverage or owner decisions.
- **Blocked on an external condition** for heavy model trials. The operator requires exclusive access confirmed by Copilot and at least 4 GiB available system RAM. Both must be verified immediately before loading. Offline/manual reporting and CPU-only verification remain available.
- **Dependent on final integration** for integrated voice and observability sanitization, the combined backend regression, outgoing-artifact review of the merged candidate and final release decision. Copilot owns voice, observability and packaging. OpenCode owns independent benchmarking. Keep this CPU evidence attached to its exact source commit.

Use git diff --name-status 82bb3762d3524b087407f5ccad260a278aadccc5..cbf8cd4c7ba9fff895d81df9fc712ac0fa989402 for the complete file inventory and git log --reverse over the same range for implementation commits.

## Additional release evidence

The final CPU candidate returned Belagavi under Belagavi district, Gokak under Belagavi, Nanded under Nanded, and Bhokar under Nanded through the geography hierarchy endpoint. Cross-jurisdiction authorization was tested separately with scoped synthetic accounts. A retained Windows test database inherited local user/group permissions, Local System full control and Administrators full control. The test file had no explicit Everyone ACE. Effective permissions on a deployed database and its private evidence directory still require a deployment-specific check.

The findings map to object and function authorization, authentication and resource consumption in the OWASP API Security Top 10. Deterministic policy and server-side action authorization are the relevant controls for prompt injection and excessive agency. [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) · [OWASP prompt injection](https://genai.owasp.org/llmrisk/llm01-prompt-injection/) · [OWASP excessive agency](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)

## Transfer and endpoint fallback evidence

The pinned GGUF transfer reached 184,742,529 of 1,117,320,736 bytes within the 600-second transfer window. Its partial file remains outside Git. It has no verified full-file digest. The native runtime archive completed verification. Resume the same pinned transfer with HTTP range support and verify the complete digest before use. At the latest resource check 2,597,424 KiB of system RAM and 5,860 MiB of VRAM were available. The owner had not confirmed an exclusive GPU window.

Two actual POST /api/intake/draft calls used the local native configuration, E5 disabled and an isolated synthetic database. A missing inference credential produced HTTP 200, LangGraph, error_fallback, real_call=false and submitted=false. A 1,760-character complaint produced HTTP 200, LangGraph, input_limit_fallback, real_call=false and submitted=false. Neither request loaded a model.

The effective CPU environment used this focused test command for storage remediation:

    python -m pytest -p no:cacheprovider backend/tests/test_database_reliability.py -k "backup or restore" -q --tb=line

The final adapter verification used:

    python -m pytest -p no:cacheprovider backend/tests/test_llm_adapter.py -q --tb=line

The published history and local outgoing scans used:

    gitleaks git --no-banner --redact=100 --log-opts="--no-textconv origin/integration/nivaran-v4-unified origin/qa/nivaran-v4-functional" .
    gitleaks git --no-banner --redact=100 --log-opts="--no-textconv 82bb376..HEAD" .
