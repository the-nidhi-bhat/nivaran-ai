# Release verification · 19 December 2026

This is a synthetic demonstration candidate. The formal matrix is **68/69**. Voice acceptance remains open. No physical microphone result, independent evaluation or production approval is inferred from automation.

## What ran

PowerShell on Windows, using isolated development and production processes. The production suite used an application copy with the same frontend sources so the build would not replace hot reload files. The API was a real FastAPI application on loopback with disposable SQLite fixtures. The runner used provider `none`, offline model caches and no private trace export.

| Invocation | Observed result |
|---|---|
| `npm ci --ignore-scripts --no-audit` in a fresh directory with the package and lock files, then `npm audit --omit=dev` | Both exited 0. 34 packages installed and no known production dependency findings. This does not assess all application security. |
| In frontend, `npm run lint`, `npm run typecheck`, `node e2e/check-locales.cjs` | All exited 0. Both package checks run TypeScript. 605 literal labels across five areas have translation pairs. This does not establish linguistic accuracy of every dynamic message. |
| `node e2e/control-inventory.cjs` | 21 routes, 527 control and API entries, 398 active groups, zero unlinked. Six changed signatures were matched to their original source and action. The [individual interaction ledger](../reports/product-completion/sprint/controls.tsv) is historical evidence, not 398 new interaction tests. |
| `pwsh -NoProfile -File scripts/run_v4_acceptance.ps1` with the frontend path redirected to the disposable copy | Production build, 24 static pages. Playwright passed 20/20 with no skips. Lifecycle 2, accounts and geography 5, citizen phase two 3, citizen preview 4, regional 2, auditor 2, accessibility 2. No serious or critical axe violations in the tested scopes. Separate officer regression covered 320, 390, 768 and 1672 px. |
| `node e2e/review-local.cjs` | Exit 0. All four Brave logins succeeded twice. Cross-role rejection, tab isolation, refresh, logout, unauthorized replay and simulated client expiry passed. |
| `python -m pytest backend/tests/test_human_speech_benchmark.py backend/tests/test_staff_privacy_matrix.py backend/tests/test_prooflock_deadlines.py backend/tests/test_integration_m1_m8.py -q -rs --tb=short` | Exit 0. 43 passed, two dependency warnings. Includes 15 privacy matrix cases. |
| `python -m unittest scripts.test_local_review` | Exit 0. Four passed. |
| `python -m pytest backend/tests/test_human_speech_benchmark.py -q --tb=short` after adding two scored fixtures | Exit 0. Eight passed, one warning. Includes tests also counted in the earlier focused run. |
| `python -m pytest backend/tests/test_geography.py -q -rs --tb=short` with the authorized nationwide reference | 23 passed, one demo-only skip. The separate default configuration runs in CI. |

Use the project virtual environment with `PYTHONPATH=backend` from the root. The [CI workflow](../.github/workflows/tests.yml) separates default geography from the miniature policy fixture. Both test commands print skip reasons. See the [live run history](https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml) for commit-specific results. The optional model checks depend on cached assets. A missing national database skips operator-only checks.

## One receipt, four roles

The [browser test](../frontend/e2e/lifecycle.spec.ts) and [repair helper](../frontend/e2e/verified-repair.ts) follow the same receipt from confirmation to the officer queue, evidence upload and citizen download. The first verdict returns `REOPENED`. A duplicate dispute-clearance command is rejected. The second repair and citizen verification return `CLOSED`. The administrator's scoped list reports that state, and the auditor inspects the same ID and chain. This includes real response assertions and reloads.

A [separate restart test](../backend/tests/test_prooflock_deadlines.py) checks the same synthetic corrective record across two FastAPI restarts, including the database status, prior audit prefix, owner access, non-owner exclusion and notification deduplication. It uses a different fixture from the browser test. The [privacy matrix](../backend/tests/test_staff_privacy_matrix.py) exercises sensitive-only, identity-protected, uncertain and historical incident paths. A staff grant never unmasks protected shared incident content.

## Speech evaluation

The [Hindi](speech-samples/hi-01.json) and [Marathi](speech-samples/mr-01.json) fixtures contain the exact synthetic reference, raw WAV hypothesis and Chromium hypothesis. They replay scoring without redistributing private recordings. Run the speech pytest command above for deterministic checks of the frozen text pairs. No recording is required for that check.

| Input | Word edits / words | WER | Character edits / characters | CER |
|---|---:|---:|---:|---:|
| Hindi WAV | 11/19 | 57.89% | 20/83 | 24.10% |
| Hindi Chromium | 11/19 | 57.89% | 19/83 | 22.89% |
| Marathi WAV | 14/12 | 116.67% | 36/75 | 48.00% |
| Marathi Chromium | 16/12 | 133.33% | 29/75 | 38.67% |

The scorer case-folds, normalizes to NFC, retains Unicode letters, marks and numbers, and converts other characters to whitespace. It trims and collapses spaces. Levenshtein edits are measured over whitespace-delimited words and over Unicode code points including the normalized spaces. Each rate divides total edits by total reference units. Insertions can take the rate above 100%. Empty normalized references are rejected.

The two eSpeak NG sources were mono 16-bit PCM at 22,050 Hz. Hindi lasted 7.557 seconds and Marathi 7.434 seconds. The cached faster-whisper small CPU int8 worker used explicit language hints, beam size five and voice activity detection. Loading took 5.39 seconds. Inference took 9.14 seconds for Hindi and 8.18 seconds for Marathi. Peak process working set was 707.2 MiB in this Windows run. These single-sample observations are not service-level estimates.

For new offline synthetic trials, place matching UTF-8 references and WAV files named `hi-01.txt`, `hi-01.wav`, `mr-01.txt` and `mr-01.wav` under an ignored test directory. Run from the repository root with the cached model installed.

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m scripts.benchmark_human_speech --synthetic --recordings-dir reports/acceptance-run/release19/audio --output reports/acceptance-run/release19/measured.json
```

For the local Chromium check, run `node e2e/speech-review.cjs ../reports/acceptance-run/sample16.wav ../reports/acceptance-run/hi22.wav ../reports/acceptance-run/mr22.wav` from frontend on the provisioned development machine. Supply synthetic audio only. Both runs exited 0. The browser harness uses a Web Audio stream, real MediaRecorder and the local transcription endpoint. It does not use a physical microphone. It verified permission denial, cancellation, playback, clearing and retyping an edit, failed retry, replacement permission denial, transfer and manual fallback.

Errors were already present before browser encoding. Earlier alternate prompts inserted unspoken text and faster decoding produced repetition. Those settings were excluded. No automatic spelling substitution or silent submission was added. The raw small-model output remains unreliable on these samples.

**Manual acceptance.** In Brave, open the Citizen filing form. Record one short fictional sentence in each language, including a place, date and negation. Play it back and select the matching language. Transcribe, compare and correct the result, then transfer it to the draft. Deny a replacement recording and check that the earlier edit stays available. Cancel another recording and verify the microphone indicator clears. Confirm that typing works with permission denied. Discard the draft. Report the incorrect words and permission outcome without sharing personal audio.
