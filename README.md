# NIVARAN AI

<p align="center">
  <img src="docs/assets/nivaran-banner.svg" alt="NIVARAN AI — From Complaint to Verified Resolution" width="100%">
</p>

<p align="center">
  <strong>From Complaint to Verified Resolution.</strong><br>
  <strong>CLOSED ≠ RESOLVED.</strong>
</p>

**Team VOX4RA · HackFusion 4**<br>
Policy-governed, multilingual grievance-management prototype for a synthetic Nanded district demonstration.

[![Backend CI](https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Next.js](https://img.shields.io/badge/Web-Next.js-000000?logo=next.js&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)

> **Prototype notice:** NIVARAN AI is an independent academic hackathon project. It is not an official government grievance portal, does not connect to government systems, and is not certified for production use. Its grievance, department, contact, and SLA examples are synthetic.

## On this page

- [Why NIVARAN](#why-nivaran)
- [Problem statement and research context](#problem-statement-and-research-context)
- [What is implemented](#what-is-implemented)
- [Four-role access model](#four-role-access-model)
- [Screenshots](#screenshots)
- [Architecture](#architecture)
- [Technology](#technology)
- [Evidence and limitations](#evidence-and-limitations)
- [Quick start on Windows](#quick-start-on-windows)
- [Demonstration flow](#demonstration-flow)
- [Testing](#testing)
- [Security, privacy, and licensing](#security-privacy-and-licensing)
- [Team VOX4RA](#team-vox4ra)
- [Documentation](#documentation)

## Why NIVARAN

A work order marked “complete” does not prove that a citizen's problem was
resolved. NIVARAN keeps the original grievance available through the repair
cycle and gives the citizen a chance to verify the current outcome or dispute
it. A rejected outcome can return for corrective work rather than silently
disappearing into a closed status.

The application combines ordinary workflow software with constrained,
optional local AI assistance. Models may help extract or retrieve information;
they do not authorize actions. Deterministic Category Master policy, server
authorization, human review for protected cases, and citizen confirmation
control consequential workflow decisions. English, Hindi, and Marathi UI
strings and an offline draft flow support the demonstration's accessibility
goals; completeness and conformance have not been independently certified.

The demonstration dataset is **synthetic Nanded district data**. It is not
official administrative data, an India-wide grievance dataset, or evidence
of real-world impact.

## Problem statement and research context

The supplied HackFusion brief asks teams to turn a traditional
submit-and-wait grievance portal into a proactive, multi-agent redressal
system. It highlights multilingual voice/text intake, Category Master policy,
case retrieval, duplicate grouping, delay alerts, backend actions, and human
oversight. The repository's supplied excerpt does not contain a problem
statement identifier, so none is claimed. See the
[official problem-statement excerpt](reference/HackFusion_Official_Problem_Statement_Excerpt.txt).

The prototype's design motivation is supported by research on
technology-assisted grievance redressal and low-literacy interfaces; those
studies do not demonstrate NIVARAN impact. No official government grievance
baseline statistic is asserted here. See
[research references and claim limits](research/RESEARCH_EVIDENCE.md).

## What is implemented

| Capability | Current implementation and boundary |
|---|---|
| Citizen intake | FastAPI creates a server-side draft; citizen confirmation is required before submission/routing. Offline IndexedDB drafts remain local and are not submissions. |
| Policy Gate | Deterministic rules and Category Master establish authoritative category, protected-case handling, and routing; model suggestions cannot override them. |
| Optional Qwen assistance | Genuine local inference can produce structured advisory output. Schema/identifier validity does not establish semantic correctness. The measured Qwen category benchmark did not meet quality expectations; it cannot replace deterministic classification or route a grievance. |
| Human review | Protected/uncertain cases are held for an authorized human decision. An LLM cannot override this policy or citizen confirmation. |
| Case Memory | BM25 retrieval is implemented; multilingual E5 and hybrid retrieval are optional local paths. Retrieved cases are advisory and protected-case access filters apply. Independent incident-similarity evaluation is pending. |
| Voice intake | A local Faster-Whisper path is implemented. Its transcript is editable and needs citizen review. Human multilingual WER/CER evaluation has not been completed. |
| ProofLock | Officer completion assertion and evidence do not alone establish resolution. Eligible cases require citizen verification; disputes preserve the grievance and permit corrective work. |
| Setu offline draft | Eligible drafts can be saved locally and synchronized after connectivity returns. A local draft is not a server submission. |
| Saathi assisted filing | A citizen can grant a time-limited, revocable helper permission for one routine draft. The helper cannot submit it; the citizen confirmation boundary remains. |
| Trust Trail | Structured audit events and authorized read-only views preserve workflow history. The local trail is not an external or tamper-proof trust anchor. |
| Incident intelligence | Candidate groups use deterministic category/locality signals with optional time/E5 evidence. Grievance IDs remain distinct and candidates require review; no silent merge or independent similarity-quality claim. |
| SLA Rescue | Due-soon/overdue signals use deterministic configured-SLA rules. This is not a trained or calibrated predictor and does not authorize automatic escalation or closure. |
| Geographic/jurisdiction intelligence | A read-only external geographic snapshot can support location selection and scoped workflows. The snapshot is not bundled; the Nanded demonstration is synthetic and not verified official jurisdiction. |
| Regional administrator and auditor | Server-authorized workspaces provide jurisdiction-scoped administration and read-only audit access as implemented. Acceptance evidence is synthetic. |
| Langfuse | Optional integration scaffolding exists. Private credential setup, genuine ingestion, and anonymous public synthetic-trace verification remain pending. |

These are implementation-status descriptions, not independently validated
outcomes. See the [product scope](docs/PRODUCT_SCOPE.md) for exact boundaries.

## Four-role access model

The UI is not the security boundary. FastAPI enforces role, ownership,
jurisdiction, protected-case, and evidence-access checks on server requests.
The [API contract](docs/API_CONTRACT.md) and
[security model](docs/SECURITY_AND_TRUST.md) are authoritative.

| Role | Intended access |
|---|---|
| Citizen | Create and confirm own grievances, view permitted records and evidence, and verify or dispute an eligible current outcome. |
| Officer | Work on assigned/permitted cases, record work and evidence, and request citizen verification; cannot unilaterally decide protected cases or declare citizen-verified resolution. |
| Regional Administrator | Access permitted regional workbench functions and administrative scans within jurisdiction; cannot bypass protected-case policy. |
| Auditor | Read-only access to authorized audit views; no grievance mutation. |

## Screenshots

The linked images are repository captures of the synthetic demo. Some citizen
and regional-admin dashboard captures show loading placeholders; they are
intentionally not presented as evidence of a fully loaded dashboard. No
screenshots contain real citizen evidence or production records.

<details>
<summary>Public landing and citizen experience</summary>

![NIVARAN public landing page](docs/demo-evidence/citizen-home-desktop.png)

![Citizen geography selector on mobile](docs/demo-evidence/geography-mobile.png)

![Auditor mobile portal in Marathi](docs/demo-evidence/auditor-marathi-mobile.png)

</details>

<details>
<summary>Officer, ProofLock, and human review</summary>

![Officer workbench](docs/demo-evidence/desktop-dashboard.png)

![Officer mobile work queue](docs/demo-evidence/officer-mobile-queue.png)

![ProofLock workflow](docs/demo-evidence/prooflock.png)

![Protected-case human review](docs/demo-evidence/human-review.png)

</details>

<details>
<summary>Regional administration and auditor</summary>

![Regional administrator screen capture; loading placeholder is visible](docs/demo-evidence/regional-admin-desktop.png)

![Regional administrator mobile screen capture](docs/demo-evidence/regional-admin-mobile.png)

![Auditor ProofLock view](docs/demo-evidence/auditor-prooflock-desktop.png)

![Trust Trail audit view](docs/demo-evidence/trust-trail.png)

</details>

These are real application captures, not generated mockups. A settled citizen
dashboard and complaint-form capture were not available in the reviewed
evidence set; consult the browser acceptance suites rather than inferring
screens from these images. The regional administrator image shows a loading
placeholder and is not evidence of loaded dashboard data.

## Architecture

```mermaid
flowchart LR
    Citizen["Citizen"] --> Web["Next.js portals"]
    Officer["Officer"] --> Web
    Admin["Regional administrator"] --> Web
    Auditor["Auditor"] --> Web
    Web --> API["FastAPI API"]
    API --> Auth["Authentication, RBAC, ownership and jurisdiction"]
    Auth --> Services["Application services"]
    Services --> Policy["Deterministic Category Master and Policy Gate"]
    Services --> Workflow["Grievance and work-order workflow"]
    Workflow --> ProofLock["ProofLock and citizen verification"]
    Workflow --> DB["SQLite and evidence storage"]
    Policy --> DB
    Services --> AI["Optional local inference and retrieval"]
    AI --> Advisory["Advisory output only"]
    Advisory --> Citizen
    Workflow --> Audit["Trust Trail audit events"]
    Audit --> DB
```

```mermaid
sequenceDiagram
    actor Citizen
    participant Web as Next.js
    participant API as FastAPI
    participant Policy as Deterministic policy
    participant DB as SQLite
    participant Officer
    Citizen->>Web: Enter and review grievance
    Web->>API: POST /api/grievances
    API->>Policy: Classify and apply Category Master rules
    Policy-->>API: Deterministic candidate and policy decision
    API->>DB: Save server draft and audit event
    API-->>Web: Draft for citizen review
    Citizen->>Web: Confirm submission
    Web->>API: POST /api/grievances/{gid}/confirm
    API->>Policy: Recheck authorization and policy
    API->>DB: Persist confirmed grievance and authorized work order
    Officer->>API: Record work and completion evidence
    API->>DB: Persist work order and audit event
    API-->>Citizen: Make eligible outcome available for review
    Citizen->>API: POST /api/grievances/{gid}/feedback
    alt Citizen disputes outcome
        API->>DB: Preserve grievance and reopen corrective work
    else Citizen verifies eligible outcome
        API->>DB: Record citizen verification and audit event
    end
```

Diagrams are simplified views of the current local application, not production
deployment claims. See [architecture and detailed diagrams](docs/ARCHITECTURE.md)
and the [database schema](docs/DATABASE_SCHEMA.md).

## Technology

| Area | Actual project components |
|---|---|
| Frontend | Next.js 15.5.29, React 19.3.1, TypeScript 5.9.3, CSS |
| API and persistence | Python 3.11 Windows CPU constraints (FastAPI 0.141.1); GitHub Actions uses Python 3.12; SQLite |
| Orchestration | LangGraph 1.2.25 |
| Local language model | Qwen via configured local Transformers or llama.cpp runtime |
| Speech | Faster-Whisper 1.2.1 |
| Retrieval | BM25, multilingual E5 via sentence-transformers 6.3.0, and hybrid retrieval |
| Browser and backend tests | Playwright 1.65.1 and Pytest 9.1.1 in the Windows CPU constraint set |
| Observability | Optional Langfuse 5.3.0 integration; not yet verified end-to-end |
| CI | GitHub Actions backend and synthetic-data workflows |

Versions and installation constraints are in the
[frontend package manifest](frontend/package.json),
[frontend lockfile](frontend/package-lock.json), [backend requirements](backend/requirements.txt), and
[Windows CPU constraints](backend/constraints-win311-cpu.txt). Model weights,
geographic reference database, and secrets are not bundled.
The displayed Python package versions are the Windows CPU constraint set;
CI installs the declared ranges on Python 3.12.

## Evidence and limitations

Evidence must be read with its scope and sample size. It does not establish
production impact or independent model quality.

- The recorded backend regression report lists **331 passed and 3 skipped**.
  Model/resource-dependent tests may skip.
- PR #7's required GitHub backend CI jobs passed. The workflow does not run
  the frontend/browser acceptance suite.
- `npm run lint` (currently TypeScript no-emit validation) and the frontend
  production build passed after the advisory-label change; the build generated
  23 static pages.
- The fresh isolated acceptance runner passed **13 Playwright tests** across
  citizen, regional-administrator, and auditor suites; its separate officer
  validator also succeeded. All six runner groups returned exit code 0.
  The runner's generated evidence is operator-local under the ignored
  `reports/acceptance-run/` directory.
- The public 32-fixture classifier controls reported routine accuracy 0.833,
  macro-F1 0.849, protected recall 1.000, and safe-abstention 1.000. These
  development controls are not an independent sealed evaluation.
- Qwen 0.5B was run **12 times**. The improved prompt produced 2 structurally
  valid Category Master identifiers but **0 semantically correct categories**;
  deterministic classification matched 10/12 public controls. A `valid`
  structured response means format/identifier checks only. Qwen output is
  advisory and is not authorized to determine the effective category or route.
  The local adapter's default model identifier is Qwen2.5-1.5B-Instruct; the
  0.5B result does not establish quality for that separate model.
- A separate 1.5B comparison made 12 genuine calls, produced 0 valid category
  identifiers, and had 120.859 seconds subsequent median latency. This is
  limited local benchmark evidence, not an independent sealed evaluation.
- Public retrieval controls: BM25 Recall@1 0.917, Recall@3/5 1.000, MRR@5
  1.000; dense E5 Recall@1/3/5 0.833 and MRR@5 0.833; hybrid Recall@1 0.917,
  Recall@3/5 1.000, MRR@5 1.000. These public controls do not replace the
  pending independent incident-similarity evaluation.
- A controlled local Faster-Whisper English smoke test transcribed
  successfully. Human multilingual WER/CER is not measured.
- A dependency audit report recorded zero findings for the audited release
  environments at that time; this is not a continuing security certification.

**Pending gates and unverified claims:** private Langfuse configuration,
genuine ingestion and public synthetic trace; nine consented human voice
recordings and WER/CER evaluation; independent sealed model-quality evaluation;
independent incident-similarity evaluation; clean-clone reproducibility;
accessibility audit; translation completeness; and verified public deployment.
Do not treat the integration checkpoint merge as evidence that these gates
passed. Historical reports and protocols are indexed in
[docs/INDEX.md](docs/INDEX.md).

## Quick start on Windows

This quick start runs the synthetic local demo without cloud AI credentials.
It assumes Python 3.11, Git, and a Node.js/npm version compatible with the
locked frontend dependencies. Optional model weights and geographic data must
be provisioned separately.

### 1. Clone and install dependencies

```powershell
git clone https://github.com/the-nidhi-bhat/nivaran-ai.git
Set-Location nivaran-ai

py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt -c backend\constraints-win311-cpu.txt

$env:NIVARAN_DB_PATH = Join-Path (Get-Location) "data\nivaran-dev.sqlite3"
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
Copy-Item frontend\.env.example frontend\.env.local
Push-Location frontend
npm ci
Pop-Location

$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
.\scripts\start_dev.ps1
$ready = $false
$deadline = (Get-Date).AddSeconds(30)
while (-not $ready -and (Get-Date) -lt $deadline) {
    try {
        Invoke-WebRequest http://127.0.0.1:8000/health -UseBasicParsing -TimeoutSec 2 | Out-Null
        $ready = $true
    } catch {
        Start-Sleep -Seconds 1
    }
}
if (-not $ready) { throw "Local API did not become ready at http://127.0.0.1:8000/health" }
python scripts\provision_demo_accounts.py
```

The startup script launches the local API and frontend. The account provisioner
prompts for four distinct synthetic-account passwords and requires at least
12 characters. It creates `demo-citizen`, `demo-officer`,
`demo-regional-admin`, and `demo-auditor`. Open `http://localhost:3000`. The API is at
`http://127.0.0.1:8000`, health check at `http://127.0.0.1:8000/health`, and
Swagger UI at `http://127.0.0.1:8000/docs`. The generated bootstrap token is
for this local demo process only; do not save or share it.

If PowerShell blocks virtual-environment activation, use
`.\.venv\Scripts\python.exe` directly for Python commands. Do not weaken
machine-wide execution policy. The root `.env.example` documents optional
backend settings; it is a template, not automatically loaded by PowerShell.
The optional external geography snapshot is not committed; see
[dataset and geography notes](docs/DATASET_AND_GEOGRAPHY.md).

### 3. Optional genuine local AI

Local models require separately provisioned weights and sufficient memory.
The project applies a **4 GiB available-RAM gate** for local model loading;
resource-constrained users should keep the deterministic fallback settings
above. No paid API or external provider is required for the fallback.

For genuine local Qwen inference, configure the local model/provider variables
documented in [AI architecture](docs/AI_ARCHITECTURE.md) and
[`.env.example`](.env.example), point to an already cached model, then restart
the backend. Keep Hugging Face and Transformers offline flags enabled if
network access is not intended. Model output remains advisory regardless of
mode. E5 retrieval is separately optional; BM25 remains the fallback.

Set the following in the same PowerShell process **before** running
`scripts\start_dev.ps1` to try the genuine local model path:

```powershell
$env:NIVARAN_LLM_PROVIDER = "local"
$env:NIVARAN_LLM_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
$env:NIVARAN_USE_E5 = "1"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
```

This uses cached weights only; if they are absent, do not disable offline
mode unless you intentionally authorize a model download. E5 may fall back
to BM25 when unavailable. The measured Qwen 0.5B benchmark does not establish
quality for the configured 1.5B model.

## Demonstration flow

1. A citizen enters a synthetic complaint and reviews the server-created draft.
2. The citizen confirms; deterministic policy applies Category Master and
   human-review rules.
3. An authorized officer records a work order, actions, and completion evidence.
4. The citizen reviews the current outcome and disputes it if the issue remains.
5. Corrective work is recorded under the original grievance.
6. The citizen verifies an eligible outcome; the auditor inspects the read-only
   Trust Trail.

See the detailed [demo instructions](docs/DEMO_SCRIPTS.md). “Closed” is not treated as
proof that the issue was resolved.

## Testing

Run commands from the repository root unless noted.

### Backend and synthetic-data checks

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) "backend")
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m pytest backend\tests -q
python evals\data_audit.py
python evals\time_holdout.py
```

The time-holdout and public-fixture evaluations are development evidence, not
independent sealed evaluation.

### Frontend

```powershell
Push-Location frontend
npm ci
npm run lint
npm run typecheck
npm run build
Pop-Location
```

`lint` and `typecheck` currently both run TypeScript's no-emit check.

### Isolated four-portal acceptance

The runner uses fresh synthetic fixtures and model-free deterministic
configuration; it does not submit external messages or use the standard demo
database. Install the project's test dependencies, frontend packages, and
Playwright Chromium first:

```powershell
py -3.11 -m venv .venv-v4
.\.venv-v4\Scripts\python.exe -m pip install --upgrade pip
.\.venv-v4\Scripts\python.exe -m pip install -r backend\requirements.txt -c backend\constraints-win311-cpu.txt
Push-Location frontend
npm ci
npx playwright install chromium
Pop-Location
.\scripts\run_v4_acceptance.ps1 -RestoreStandardRuntime
```

The runner writes timestamped evidence under the ignored
`reports/acceptance-run/` directory, restores its environment changes, and
rebuilds the normal frontend runtime when requested. See
[acceptance runner details](docs/TEST_REPORT.md).

### Security and dependency checks

The repository includes focused authorization and privacy tests in
`backend\tests`; run the backend suite above for them. For a fresh dependency
audit, use the project's current manifests/lockfile and your organization's
approved audit tooling. For example:

```powershell
Push-Location frontend
npm audit
Pop-Location
python -m pip install pip-audit
python -m pip_audit -r backend\requirements.txt
```

Do not interpret a clean dependency audit as a security certification. See
[security and trust](docs/SECURITY_AND_TRUST.md).

## Security, privacy, and licensing

- Server-side authorization checks apply to roles, ownership, jurisdiction,
  protected cases, and evidence access.
- Deterministic policy controls consequential decisions. LLM output cannot
  authorize routing, work-order mutation, protected-case resolution, or
  citizen verification.
- External AI providers are not part of the default offline demo. Minimize and
  mask data before any optional prompt, embedding, or trace. Do not send raw
  PII to cloud AI.
- Never auto-close sensitive or identity-protected cases. Citizen confirmation
  is required after server draft creation; offline drafts are not submissions.
- Do not send email, WhatsApp, or mock webhook identifiers externally.
- Store local credentials and environment files outside version control.

The repository currently has **no root license file**. No MIT license is
asserted; owner/rights-holder authorization and third-party compatibility must
be confirmed before licensing original project code. Bundled fonts include
SIL Open Font License notices. Third-party assets/data/model terms are
separate; see [third-party notices](THIRD_PARTY_NOTICES.md). No verified
private vulnerability-reporting channel is currently configured; see
[SECURITY.md](SECURITY.md).

## Team VOX4RA

- **Nidhi — Team Lead:** Backend Engineering, Artificial Intelligence,
  Agentic AI Systems.
- **Arati:** Frontend Development, UI/UX, Documentation.
- **Samrudhi:** Backend Development, API Integration.
- **Shreya:** Multilingual Support, Accessibility, Documentation.

These are owner-approved assigned responsibilities, not a reconstruction of
individual Git contribution statistics. Git history and branch evidence are
preserved in the [contributor integration matrix](docs/CONTRIBUTOR_INTEGRATION_MATRIX.md).

## Documentation

Start at the [documentation index](docs/INDEX.md) for product scope, API,
architecture, AI, privacy, accessibility, data, testing, evaluation protocols,
and release evidence. See the [changelog](CHANGELOG.md). Contributions should
follow the root [CONTRIBUTING.md](CONTRIBUTING.md) guide.

## Project status

PR #7's integration checkpoint is merged into `main`. That merge did **not**
certify model quality, human voice accuracy, independent evaluation,
observability, accessibility, translation completeness, or production
readiness. No public deployment or official government integration is claimed.
The pending external gates remain open as listed above.
