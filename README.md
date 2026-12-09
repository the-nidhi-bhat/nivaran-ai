<p align="center">
  <img src="docs/assets/nivaran-banner.svg" alt="NIVARAN AI — From Complaint to Verified Resolution. CLOSED is not RESOLVED." width="100%">
</p>

<p align="center">
  <strong>From Complaint to Verified Resolution.</strong><br>
  <strong>CLOSED ≠ RESOLVED</strong>
</p>

<p align="center"><strong>Team VOX4RA · HackFusion 4</strong></p>

<p align="center">
  <a href="https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml"><img src="https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml/badge.svg?branch=main" alt="Backend CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white" alt="Python 3.11 and 3.12"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/API-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="https://nextjs.org/"><img src="https://img.shields.io/badge/Web-Next.js-000000?logo=next.js&logoColor=white" alt="Next.js"></a>
  <a href="https://www.typescriptlang.org/"><img src="https://img.shields.io/badge/TypeScript-5.x-3178C6?logo=typescript&logoColor=white" alt="TypeScript"></a>
  <img src="https://img.shields.io/badge/license-pending%20approval-lightgrey" alt="Project license approval pending">
</p>

> **Prototype notice:** NIVARAN AI is an independent academic hackathon project, not an official government service. It does not connect to government systems and is not certified for production. The grievance, department, location, and SLA examples use synthetic Nanded district demonstration data.

## The idea

A completed work order records an officer's assertion. It does not prove that the reported problem was fixed. NIVARAN keeps the original grievance available for citizen verification, dispute, and corrective work.

**CLOSED ≠ RESOLVED.** An eligible case can close only after citizen confirmation. Sensitive or identity-protected cases remain under human review.

## Four roles, one accountable workflow

| Role | What the role can do |
|---|---|
| **Citizen** | Create and review a server draft, confirm submission, follow permitted records, and verify or dispute an eligible outcome. Offline drafts stay on the device until the citizen resumes and confirms. |
| **Officer** | Work on authorized cases, record work and evidence, and submit a completion assertion. An officer cannot independently claim citizen-verified resolution. |
| **Regional Administrator** | Use authorized regional administration and oversight within delegated jurisdiction; cannot bypass protected-case policy. |
| **Auditor** | Inspect authorized, scoped records through read-only views. The auditor cannot mutate a grievance. |

Authorization is enforced by FastAPI, not by hiding buttons in the browser. See the [API contract](docs/API_CONTRACT.md) and [security and trust model](docs/SECURITY_AND_TRUST.md).

## Eight core innovations

1. **ProofLock — citizen-verified outcomes.** Work completion and evidence are recorded, then the citizen confirms or disputes the current result. Corrective work preserves the original grievance and its history.
2. **Policy Gate — deterministic authority.** Category Master flags and deterministic rules control category eligibility, protected-case handling, and routing. Advisory model output cannot override policy or confirmation.
3. **Setu — offline continuity.** Eligible text can be saved locally and synchronized later. Local drafts are not encrypted in this prototype and are **not submissions**.
4. **Saathi — consent-based assistance.** A citizen may authorize limited help preparing a routine draft. The citizen retains control of final wording and submission.
5. **Trust Trail — inspectable history.** Structured local events and scoped audit views make workflow changes inspectable. This is not a public, tamper-proof ledger.
6. **Case Memory — retrieval with boundaries.** BM25 is the fallback; optional local E5 and hybrid paths return advisory evidence. Protected records are filtered and retrieval does not authorize actions.
7. **RootCause Radar — reviewable grouping.** Deterministic signals can suggest related cases for authorized human review. Individual complaints remain separate; no silent merging or causal claim is made.
8. **SLA Rescue — explainable timing.** Due-date rules surface operational warnings and recorded scans. This is not a trained predictor and does not automatically close cases.

## Screenshots

These are captures of the actual synthetic application, not generated mockups. They contain no real grievance records.

| Citizen · desktop | Officer · desktop |
|---|---|
| ![Citizen landing page with complaint and tracking paths](docs/demo-evidence/citizen-home-desktop.png) | ![Officer dashboard and authorized work queue](docs/demo-evidence/desktop-dashboard.png) |

| Regional administrator · desktop | Auditor · ProofLock |
|---|---|
| ![Regional administrator dashboard with loaded synthetic metrics](docs/demo-evidence/regional-admin-desktop.png) | ![Read-only auditor view of a ProofLock record](docs/demo-evidence/auditor-prooflock-desktop.png) |

### Mobile views

| Citizen | Officer | Regional administrator | Auditor |
|---|---|---|---|
| ![Citizen dashboard on a mobile viewport](docs/demo-evidence/citizen-dashboard-mobile.png) | ![Officer work queue on a mobile viewport](docs/demo-evidence/officer-mobile-queue.png) | ![Regional administrator workspace on a mobile viewport](docs/demo-evidence/regional-admin-mobile.png) | ![Auditor workspace in Marathi on a mobile viewport](docs/demo-evidence/auditor-marathi-mobile.png) |

## How the decision boundary works

```mermaid
flowchart LR
  Citizen["Citizen text or reviewed transcript"] --> Intake["FastAPI intake"]
  Intake --> Deterministic["Deterministic classifier and Category Master"]
  Intake -. optional local inference .-> Advisory["Unvalidated advisory output"]
  Deterministic --> Draft["Server draft for citizen review"]
  Advisory --> Draft
  Draft --> Confirm["Citizen confirms submission"]
  Confirm --> Gate{"Deterministic Policy Gate"}
  Gate -->|"Eligible routine case"| Assigned["Authorized assignment and work order"]
  Gate -->|"Protected or uncertain"| Human["Human review or safe abstention"]
  Assigned --> Assertion["Officer completion assertion"]
  Assertion --> Verify{"Citizen verifies outcome?"}
  Verify -->|"Yes, eligible"| Closed["CLOSED"]
  Verify -->|"No or partial"| Corrective["REOPENED or PARTIALLY_RESOLVED"]
  Corrective --> Assigned
```

```mermaid
stateDiagram-v2
  [*] --> DRAFT: server draft created
  DRAFT --> ASSIGNED: citizen confirms and policy allows
  DRAFT --> HUMAN_REVIEW: protected or unresolved scope
  ASSIGNED --> AWAITING_CITIZEN: officer completion assertion
  AWAITING_CITIZEN --> CLOSED: eligible case and citizen confirms
  AWAITING_CITIZEN --> REOPENED: citizen disputes
  AWAITING_CITIZEN --> PARTIALLY_RESOLVED: citizen reports partial outcome
  REOPENED --> ASSIGNED: authorized corrective work
  PARTIALLY_RESOLVED --> ASSIGNED: authorized corrective work
  HUMAN_REVIEW --> ASSIGNED: authorized human review permits routing
```

These are grievance states, not proof of physical repair. The detailed system, security, Setu, and end-to-end diagrams are in [Architecture](docs/ARCHITECTURE.md).

## AI: implemented, measured, and bounded

The application supports genuine optional **local** model inference. That does not make an output validated advice, and validated advice does not make it an authoritative decision. A model suggestion cannot set the effective grievance category, route work, clear human review, or close a case. Deterministic classification, the Category Master, the Policy Gate, human review, and citizen confirmation remain in control.

| Evidence | Measured result | What it does **not** establish |
|---|---:|---|
| Qwen 0.5B · 12 genuine local calls | Improved prompt: 2 structurally valid Category Master IDs, **0 semantically correct categories**. Deterministic classification matched 10/12 public controls. | No release certification or authority for model categories. |
| Separate Qwen 1.5B comparison · 12 calls | 0 valid category IDs; subsequent median latency 120.859 s. | No quality claim for other models, hardware, or languages. |
| Public 32-fixture deterministic classifier controls | Routine accuracy 0.833; macro-F1 0.849; protected recall and safe abstention 1.000. | Not a sealed, independent, or human-labeled evaluation. |
| Public retrieval controls | BM25 Recall@1 0.917, Recall@3/5 1.000, MRR@5 1.000. Dense E5 Recall@1/3/5 and MRR@5 0.833. Hybrid Recall@1 0.917, Recall@3/5 and MRR@5 1.000. | Not independent incident-similarity quality or production relevance. |

The result `category_output_status: valid` means format and Category Master identifier checks passed; it does not mean the category is semantically correct. The 1.5B and 0.5B runs are separate experiments. Full evidence and limits are in the [independent evaluation manifest](docs/INDEPENDENT_EVALUATION_MANIFEST.md) and [latest verification report](reports/gate_verification_2026-12-08.json).

## Architecture at a glance

```mermaid
flowchart TD
  Roles["Citizen · Officer · Regional Admin · Auditor"] --> Web["Next.js 15 / React"]
  Web --> API["FastAPI /api routes"]
  API --> Auth["Bearer auth · ownership · jurisdiction"]
  Auth --> Services["Application services"]
  Services --> Policy["Category Master · deterministic Policy Gate"]
  Services --> Lifecycle["Grievances · work orders · ProofLock"]
  Services --> Retrieval["BM25 · optional cached E5"]
  Services --> Events["Local audit and notification records"]
  Lifecycle --> SQLite[("SQLite")]
  Policy --> SQLite
  Events --> SQLite
  Retrieval -. optional advisory .-> Web
  LocalModel["Optional cached local model"] -. advisory only .-> Web
  Geography["Optional external read-only geography DB"] --> API
  API -. optional sanitized private export .-> Langfuse["Langfuse"]
```

The model has no direct database, authorization, routing, work-order, or closure tool. Langfuse is optional and is not configured in the default environment. The geography database and model weights are not bundled. See [AI architecture](docs/AI_ARCHITECTURE.md), [database schema](docs/DATABASE_SCHEMA.md), and [dataset and geography notes](docs/DATASET_AND_GEOGRAPHY.md).

## Run locally on Windows

**Requirements:** Git, Python 3.11, Node.js 20 LTS, and PowerShell. No paid API, cloud model, or external hosting is needed for the deterministic demo.

```powershell
git clone https://github.com/the-nidhi-bhat/nivaran-ai.git
Set-Location nivaran-ai

py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -c backend\constraints-win311-cpu.txt

Push-Location frontend
npm ci
Pop-Location

$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
.\scripts\start_dev.ps1 -DbPath (Join-Path (Get-Location) "data\nivaran-dev.sqlite3")
```

Wait for the local API, then provision distinct synthetic accounts. The script prompts privately; it prints usernames only.

```powershell
$deadline = (Get-Date).AddSeconds(30)
do {
    try {
        Invoke-WebRequest http://127.0.0.1:8000/health -UseBasicParsing -TimeoutSec 2 | Out-Null
        break
    } catch {
        if ((Get-Date) -ge $deadline) { throw "Local API did not become ready." }
        Start-Sleep -Seconds 1
    }
} while ($true)

.\.venv\Scripts\python.exe scripts\provision_demo_accounts.py
```

Open [http://localhost:3000](http://localhost:3000). The API health check is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health), and local API docs are [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). The root `.env.example` is documentation only; PowerShell does not load it automatically. Keep generated credentials in the current private shell, never in source control.

### Test and build

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) "backend")
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
.\.venv\Scripts\python.exe -m pytest backend\tests -q --tb=short

Push-Location frontend
npm run lint
npm run typecheck
npm run build
Pop-Location
```

`lint` and `typecheck` currently both run TypeScript's no-emit check. The isolated browser runner provisions fresh synthetic fixtures and never uses the standard demo database:

```powershell
py -3.11 -m venv .venv-v4
.\.venv-v4\Scripts\python.exe -m pip install -r backend\requirements.txt -c backend\constraints-win311-cpu.txt
Push-Location frontend
npm ci
npx playwright install chromium
Pop-Location
.\scripts\run_v4_acceptance.ps1 -RestoreStandardRuntime
```

The acceptance runner covers account/geography, citizen, regional administrator, auditor, officer, and automated accessibility checks. It restores the standard frontend production build. See [testing evidence](docs/TEST_REPORT.md) for exact results and limitations.

The 9 December isolated run passed the automated axe check across all four
portals with no serious or critical findings. Human keyboard, screen-reader,
zoom, and native-speaker reviews remain pending; this is not WCAG certification.

## Still pending — do not claim as passed

- Private Langfuse credentials, genuine application ingestion, and signed-out public synthetic-trace verification.
- Nine consented English/Hindi/Marathi human recordings and WER/CER measurement.
- Independent sealed model-quality, retrieval, and incident-similarity scoring.
- A clean-clone reproducibility check on the final published commit.
- Human accessibility review and native-speaker translation-completeness review.
- Any verified public deployment or field-impact measurement.

Exact operator commands, local-only evaluation schemas, and prerequisites are in the [final owner checklist](FINAL_OWNER_CHECKLIST.md). Current findings and historical evidence are indexed in [docs/INDEX.md](docs/INDEX.md).

## Team VOX4RA

- **Nidhi — Team Lead, Backend and AI**
- **Arati — Frontend and Documentation**
- **Samrudhi — Backend**
- **Shreya — Multilingual Support, Accessibility and Documentation**

These are owner-approved team roles. Preserved commit authorship and branch history are recorded separately in the [contributor integration matrix](docs/CONTRIBUTOR_INTEGRATION_MATRIX.md).

## Documentation and licensing

- [Product scope](docs/PRODUCT_SCOPE.md) · [API contract](docs/API_CONTRACT.md) · [Security and trust](docs/SECURITY_AND_TRUST.md)
- [Architecture](docs/ARCHITECTURE.md) · [Known limitations](docs/KNOWN_LIMITATIONS.md) · [Test report](docs/TEST_REPORT.md)
- [Independent evaluation](docs/INDEPENDENT_EVALUATION_MANIFEST.md) · [Human voice protocol](docs/HUMAN_VOICE_PROTOCOL.md) · [Langfuse setup](docs/LANGFUSE_SETUP.md)
- [Contributing](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security reporting status](SECURITY.md) · [Changelog](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY_NOTICES.md) · [Proposed license](LICENSE_PROPOSAL.md) · [Documentation index](docs/INDEX.md)

**Project license: pending rights-holder authorization.** There is no root `LICENSE` file, and the repository does not claim MIT or another project-wide license. The proposal covers only original material whose owners authorize it; third-party assets, organizer data, dependencies, and model weights retain their separate terms.
