<p align="center">
  <img src="docs/assets/nivaran-banner.svg" alt="NIVARAN AI — From Complaint to Verified Resolution. CLOSED is not RESOLVED." width="100%">
</p>

[Integration candidate, local demo and release limitations](docs/INTEGRATION_CANDIDATE.md)

<p align="center">
  <strong>From Complaint to Verified Resolution.</strong><br>
  <strong>CLOSED ≠ RESOLVED</strong>
</p>

<p align="center"><strong>Team VOX4RA · HackFusion 4</strong></p>

<p align="center">
  <a href="https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml"><img src="https://github.com/the-nidhi-bhat/nivaran-ai/actions/workflows/tests.yml/badge.svg?branch=main" alt="Backend CI"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%20%7C%203.12-3776AB?logo=python&logoColor=white" alt="Python 3.11 and 3.12"></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-API-6B4EFF?logo=fastapi&logoColor=white" alt="FastAPI"></a>
  <a href="https://nextjs.org/"><img src="https://img.shields.io/badge/Next.js-Web-111827?logo=next.js&logoColor=white" alt="Next.js"></a>
  <a href="https://www.typescriptlang.org/"><img src="https://img.shields.io/badge/TypeScript-5.x-7C3AED?logo=typescript&logoColor=white" alt="TypeScript"></a>
</p>

NIVARAN AI is a human-centered grievance workflow prototype designed to make the path from citizen report to verified outcome accountable. Citizens retain control of submission and can confirm or dispute eligible outcomes; officers record work, while deterministic policy and human review govern sensitive decisions.

## The principle

An officer's completion report is an assertion—not proof of resolution. **CLOSED ≠ RESOLVED**: eligible cases close only after citizen confirmation.

## Four roles. One accountable workflow.

| Role | Responsibility |
|---|---|
| **Citizen** | Prepare and confirm a grievance; track, verify, or dispute its progress. |
| **Officer** | Work authorized cases and record completion evidence. |
| **Regional Administrator** | Oversee authorized operations within delegated jurisdiction. |
| **Auditor** | Review scoped records through read-only views. |

Authorization and policy are enforced by the server, not by the interface.

## Eight core innovations

1. **ProofLock** — citizen verification and corrective work preserve the grievance history.
2. **Policy Gate** — deterministic rules control category eligibility, protected-case handling, and routing.
3. **Setu** — local drafts can continue across connectivity gaps; a draft is not a submission.
4. **Saathi** — consent-based help prepares routine drafts while the citizen controls final wording and submission.
5. **Trust Trail** — structured events make workflow changes inspectable.
6. **Case Memory** — filtered retrieval provides advisory evidence, never authority to act.
7. **RootCause Radar** — reviewable signals suggest related cases without merging complaints.
8. **SLA Rescue** — explainable due-date rules surface operational warnings.

## System architecture

```mermaid
flowchart TB
  Roles["Citizen · Officer · Regional administrator · Auditor"] --> Web["Next.js portals"]
  Web --> API["FastAPI API boundary"]
  API --> Auth["Authentication · role · ownership · jurisdiction"]
  Auth --> Core["Application services<br/>Deterministic Policy Gate · ProofLock<br/>Filtered Case Memory · audit events"]
  Core --> DB[("SQLite")]
  Model["Optional local model"] -. "advisory only" .-> Advisory["Unvalidated suggestion"]
  Advisory -. "draft assistance only" .-> Web
  Core -. "optional sanitized private export" .-> Langfuse["Langfuse"]
```

### ProofLock lifecycle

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

### Agentic AI workflow

```mermaid
flowchart TD
  Input["Citizen describes an issue"] --> Intake["FastAPI intake"]
  Intake --> Graph["LangGraph orchestration"]
  Graph --> Classifier["Deterministic classifier"]
  Graph -. "optional local model" .-> Model["Unvalidated advisory suggestion"]
  Classifier --> Draft["Citizen reviews an editable draft"]
  Model -. "advisory text only" .-> Draft
  Draft --> Confirm["Citizen confirms submission"]
  Confirm --> Gate["Category Master and deterministic Policy Gate"]
  Gate --> Decision{"Policy outcome"}
  Decision -->|"Eligible routine case"| Route["Authorized assignment"]
  Decision -->|"Protected or uncertain"| Human["Human review or safe abstention"]
  Route --> Work["Officer records work"]
  Work --> Verify["Citizen verifies outcome"]
  Verify -->|"Confirmed"| Closed["CLOSED"]
  Verify -->|"Disputed or partial"| Corrective["Corrective workflow"]
  Corrective --> Route
```

Model output is advisory; it cannot set authoritative categories, route work, clear human review, or close a case. Deterministic classification, the Policy Gate, human review, and citizen confirmation remain in control. See the [AI architecture](docs/AI_ARCHITECTURE.md) and [security and trust model](docs/SECURITY_AND_TRUST.md) for implementation boundaries.

## Technology

**Frontend:** Next.js 15, React, TypeScript

**Backend:** Python, FastAPI, SQLite

**Workflow and retrieval:** LangGraph, deterministic policy, BM25, optional cached local models

**Quality:** pytest, Playwright, axe accessibility smoke checks, GitHub Actions

## Verified engineering

- The Playwright suite now includes a Hindi and Marathi delegated review scenario alongside the 16 earlier checks. See the [tracker](docs/EXECUTION_TRACKER.md) for evidence.
- Automated accessibility scans ran on **all four portals**.
- The standard frontend production build passed and generated **23 pages**.
- Role, ownership, jurisdiction, protected-case, and citizen-confirmation boundaries are enforced server-side.

See the [current execution tracker](docs/EXECUTION_TRACKER.md) and [portal screenshots](docs/demo-evidence/portals). These are project verification results, not a claim of production certification or independent model quality. See the [test report](docs/TEST_REPORT.md), [independent evaluation manifest](docs/INDEPENDENT_EVALUATION_MANIFEST.md), and [known limitations](docs/KNOWN_LIMITATIONS.md) for full evidence and measurement boundaries.

## Run locally on Windows

**Requirements:** Git, Python 3.11, Node.js 20 LTS, and PowerShell.

```powershell
git clone https://github.com/the-nidhi-bhat/nivaran-ai.git
Set-Location nivaran-ai

py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt -c backend\constraints-win311-cpu.txt

Push-Location frontend
npm ci
Pop-Location

$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
py -3.11 scripts\build_demo_geography.py
.\scripts\start_dev.ps1 -DbPath (Join-Path (Get-Location) "data\nivaran-dev.sqlite3")
```

The geography builder uses only its checked-in synthetic fixture, creates
`data\demo_geography.sqlite3` (ignored by Git), and can be omitted because
backend startup creates it when absent. Set `NATIONAL_DB_PATH` only to an
operator-approved read-only SQLite dataset; an invalid explicit value is an
error, not a reason to fall back to demo geography.

After the API starts, provision synthetic demo accounts:

```powershell
.\.venv\Scripts\python.exe scripts\provision_demo_accounts.py
```

Use [the four-role guide](docs/FOUR_ROLE_DEMO.md) for account names, the
synthetic repair walkthrough, restore instructions and the isolated acceptance
command. Run the provisioner in the same shell as startup.

Open [http://localhost:3000](http://localhost:3000). The API health check is [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health); local API documentation is [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs). The bootstrap script prompts for credentials; keep them private and out of source control.

## Repository map

```text
backend/       API, policy, workflow, and backend tests
frontend/      Four role-based portals and browser tests
docs/          Architecture, contracts, safeguards, and evidence
evals/         Evaluation schemas and aggregate scoring tools
scripts/       Local setup, acceptance, and evaluation utilities
```

## Documentation

- **Product and design:** [Product scope](docs/PRODUCT_SCOPE.md) · [Architecture](docs/ARCHITECTURE.md) · [AI architecture](docs/AI_ARCHITECTURE.md)
- **Contracts and safeguards:** [API contract](docs/API_CONTRACT.md) · [Security and trust](docs/SECURITY_AND_TRUST.md) · [Known limitations](docs/KNOWN_LIMITATIONS.md)
- **Evidence:** [Test report](docs/TEST_REPORT.md) · [Independent evaluation](docs/INDEPENDENT_EVALUATION_MANIFEST.md) · [Documentation index](docs/INDEX.md)
- **Contributing:** [Contribution guide](CONTRIBUTING.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security reporting](SECURITY.md)

## Team VOX4RA

- **Nidhi** — Team Lead, Backend & AI
- **Arati** — Frontend & UI & UX
- **Vaishnavi** — Pitcher
- **Samruddhi** — Backend
- **Shreya** — Multilingual Support, Accessibility & Documentation


## Contribution and license

Contributions are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md). Project-wide licensing is **pending rights-holder authorization**; no root `LICENSE` is present. See the [license proposal](LICENSE_PROPOSAL.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

> NIVARAN AI is an independent HackFusion 4 hackathon prototype, not a government service. Demonstration records use synthetic data.
