# NIVARAN AI

**A repair claim should give the citizen a decision, not just a notification.**

Team VOX4RA · HackFusion 4 · English · हिन्दी · मराठी

[Try it locally](#run-locally) · [Follow one grievance](#a-four-minute-demonstration) · [Check the evidence](#verification) · [Read the API contract](docs/API_CONTRACT.md)

## Closed ≠ Resolved

A school’s public tap has been dry since Tuesday. An officer reports a repair. The next morning, there is still no water. If the ticket disappears at the first completion claim, the person who knows the repair failed has to start again.

NIVARAN keeps that report attached to the **same grievance ID**. The citizen can inspect the evidence, dispute the claim and review the corrective work. An auditor can later trace why the case changed state and who was authorized to change it.

This is an independent public-service prototype. The demonstration uses synthetic Nanded records. Geographic reference coverage does not imply a government partnership, live agency assignment or field deployment.

## Who can do what?

| Portal | What the person does | Where authority stops |
|---|---|---|
| Citizen · `/citizen/dashboard` | Prepare a report, confirm submission, track work and accept or challenge a repair | Access is limited to authorized records. A saved draft is not a submission. |
| Officer · `/officer` | Work the assigned queue, record actions and supply evidence | Assignment and jurisdiction checks apply. A completion claim cannot substitute for citizen verification. |
| Regional administrator · `/admin` | Oversee scoped cases, manage staff, review disputes and authorize corrective work | Review privileges depend on scope and delegation. Protected information stays masked. |
| Auditor · `/auditor` | Inspect authorized decisions, policy reasons and history | Read-only access grants no power to change a grievance. |

### From first report to verified repair

```mermaid
flowchart TD
  D[Server draft] --> C{Citizen confirms?}
  C -->|Edit| D
  C -->|Yes| P{Policy and routing checks}
  P -->|Needs review| H[Authorized human review]
  H -->|Work authorized| W[Assigned work order]
  P -->|Routine and eligible| W
  W --> E[Officer records completion and evidence]
  E --> V{Citizen reviews latest claim}
  V -->|Unresolved or partial| R[Reopened with dispute]
  R --> A[Review and authorize corrective work]
  A --> W
  V -->|Fixed| G{Closure policy}
  G -->|Eligible| F[Closed with verification]
  G -->|Protected| S[Authorized final review]
  S -->|Approved| F
```

**AI understands and recommends. Policy authorizes. Humans supervise. Citizens verify.**

- **ProofLock** connects feedback to the relevant work order. A rejected claim stays in the history when a new order is issued. Silence does not establish that the problem was fixed.
- **Policy Gate** applies Category Master rules for sensitivity, identity protection, department routing, deadlines and closure eligibility. A model suggestion cannot overrule those rules.
- **Trust Trail** exposes the recorded actions and reasons available to the viewer. Chain checks help identify inconsistent history. They cannot prove a physical repair happened.
- **Setu** keeps offline drafts in the browser. Retrying synchronization uses a stable operation identifier. A server receipt and a separate confirmation distinguish a filed grievance from a local copy.
- **Saathi** supports consent-based assisted preparation. The citizen retains control of the draft and submission.
- **Multilingual access** includes a language switch, Easy Mode and editable voice input. Speech is experimental. Check names, dates and negation against the recording, or type directly.

## Architecture

```mermaid
flowchart LR
  subgraph Browser
    UI[Next.js and React portals]
    UI <--> IDB[(IndexedDB draft queue)]
  end
  subgraph API[FastAPI application]
    Auth[Session and scope checks]
    Flow[Grievance and work-order handlers]
    Policy[Category Master and policy checks]
    AI[Optional classification, retrieval and speech]
    Auth --> Flow
    Flow <--> Policy
    Flow <--> AI
  end
  UI -->|HTTP requests| Auth
  Flow <--> DB[(SQLite cases, accounts and audit history)]
  Flow <--> Evidence[Private evidence storage]
  Flow --> Geo[(Geographic reference)]
```

The boxes inside FastAPI describe modules in one application. SQLite stores transactional state. The geography reference is separate. Argon2id protects stored passwords. The TypeScript client consumes the [API contract](docs/API_CONTRACT.md). For example, `POST /api/grievances` creates a draft and `POST /api/grievances/{id}/confirm` requests submission.

BM25 is the default retrieval method. Cached multilingual E5 can suggest incident groups for review without merging individual complaints. Local faster-whisper can transcribe consented audio. The core demonstration works without paid inference, remote tracing or a cloud account. Model availability and the quality of the response are separate questions.

## Run locally

Use Git, Python 3.11, Node.js 20 or later, npm and PowerShell on Windows. The commands below use the repository’s Windows CPU constraints. GitHub Actions separately exercises the backend on Linux with Python 3.12.

### 1. Install and prepare synthetic geography

```powershell
git clone https://github.com/the-nidhi-bhat/nivaran-ai.git
Set-Location nivaran-ai
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -c backend/constraints-win311-cpu.txt
npm --prefix frontend ci
.\.venv\Scripts\python.exe scripts/build_demo_geography.py
```

The builder uses the checked-in synthetic fixture. The API initializes its application database on startup. Back up existing databases and private evidence before using a newer version. Keep `NATIONAL_DB_PATH` unset for the ordinary demo. An explicit operator override must point to a valid, authorized reference.

### 2. Start both services and provision test accounts

From the repository root in one PowerShell session, generate a temporary bootstrap secret without printing it.

```powershell
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = [guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N")
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
.\scripts\start_dev.ps1 -DbPath (Join-Path (Get-Location) "data/nivaran-dev.sqlite3")
```

Wait for [API health](http://127.0.0.1:8000/health) to respond. Then run the provisioner from the same session. It prompts for private passwords. Use unique synthetic credentials. Never put passwords in a URL or commit them.

```powershell
.\.venv\Scripts\python.exe scripts/provision_demo_accounts.py
Remove-Item Env:NIVARAN_AUTH_BOOTSTRAP_TOKEN
```

Open [the site](http://localhost:3000), [portal directory](http://localhost:3000/portals) or [interactive API docs](http://127.0.0.1:8000/docs). Stop the two development processes with Ctrl+C in their terminals. Restart without the bootstrap variable after initial provisioning. Regular citizens can also register through the site.

**Prepared demonstration machine only.** The [one-click Windows demo](docs/FOUR_ROLE_DEMO.md) requires the isolated development server, approved synthetic database and current user’s encrypted vault. Ordinary installs use normal sign-in. Never forward the demo ports or enable the bridge on a public host.

### Configuration and privacy

| Settings | Purpose |
|---|---|
| `NIVARAN_DB_PATH`, `NIVARAN_PRIVATE_EVIDENCE_DIR` | Application database and restricted evidence location |
| `NATIONAL_DB_PATH` | Optional read-only geographic reference |
| `NIVARAN_AUTH_BOOTSTRAP_TOKEN`, `NIVARAN_CORS_ORIGINS` | Initial administrator provisioning and permitted browser origins |
| `NEXT_PUBLIC_NIVARAN_API_BASE` | Public API address baked into the frontend build. Never put secrets in public variables. |
| `NIVARAN_LLM_PROVIDER`, `NIVARAN_USE_E5`, `NIVARAN_GROUPING_E5`, `NIVARAN_WHISPER_MODEL` | Optional inference and local model selection |

See [the environment template](.env.example) and [security model](docs/SECURITY_AND_TRUST.md). Use fictional details. Keep private recordings, evidence, credentials and traces out of Git. Do not send raw personal information to a model provider. An offline draft can remain on the device. Avoid shared browsers for private reporting.

## A four-minute demonstration

Use separate browser profiles and pre-provisioned accounts in the same synthetic district. Choose a routine water-supply case with a matching officer. Keep the receipt ID visible throughout.

| Time | Show the audience |
|---|---|
| 0:00–0:50 | **Citizen.** Report “The public water tap beside the school has been dry since Tuesday.” Review the category and location. Show the draft, confirm and copy the ID. |
| 0:50–1:30 | **Officer.** Find the ID, claim the assigned work and record the first repair with synthetic evidence. Refresh the citizen view. |
| 1:30–2:10 | **Citizen.** Inspect the evidence and report that water still does not flow. Show the reopened status and the original claim. |
| 2:10–3:10 | **Administrator and officer.** Review the dispute, authorize correction, then record the second repair and updated evidence. |
| 3:10–3:35 | **Citizen.** Check the latest claim and confirm that the problem is fixed. |
| 3:35–4:00 | **Auditor.** Look up that same ID in Audit Explorer. Show the recorded decisions, verification and read-only history. |

## Verification

Run these checks from a disposable clone at the repository root. The CI geography builder writes a test database there. Use a disposable environment for the browser suite because it builds against fixture ports 3100 and 8124. Stop any conflicting frontend build first.

```powershell
$env:PYTHONPATH = "backend"
.\.venv\Scripts\python.exe -m pytest backend/tests/test_geography.py -q
.\.venv\Scripts\python.exe scripts/build_ci_geography.py
$env:NATIONAL_DB_PATH = (Resolve-Path .ci-geography.sqlite3).Path
.\.venv\Scripts\python.exe -m pytest backend/tests --ignore=backend/tests/test_geography.py -q
Remove-Item Env:NATIONAL_DB_PATH
npm --prefix frontend run typecheck
npm --prefix frontend run lint
node frontend/e2e/check-locales.cjs
npm --prefix frontend run build
Push-Location frontend
npx playwright install chromium
Pop-Location
pwsh -NoProfile -File scripts/run_v4_acceptance.ps1
```

For the full backend suite use the [CI fixture sequence](.github/workflows/tests.yml). Run geography separately before setting the small CI override for the remaining tests. In particular, that fixture cannot test nationwide place-name ambiguity. The lint script runs TypeScript. There is no separate ESLint or frontend unit-test script.

| Evidence | Result and scope |
|---|---|
| Integration checkpoint `a93fe02` | [Push CI](https://github.com/the-nidhi-bhat/nivaran-ai/actions/runs/50449023886) passed 465 tests with nine skips across the two test steps. |
| Windows geography | Default 19 passed, five skipped. With the authorized national snapshot 23 passed, one demo-only skip. |
| Release verification | Fresh results and limitations are recorded in the [release report](docs/RELEASE_VERIFICATION.md). See [Actions](https://github.com/the-nidhi-bhat/nivaran-ai/actions) for the exact commit under review. |
| Human voice acceptance | Open. Two synthesized utterances demonstrate errors, not human microphone accuracy. |

### Where to inspect the code

- [Frontend](frontend) contains the Next.js routes, role components and [Playwright journeys](frontend/e2e).
- [Backend](backend/app) contains authentication, authorization, intake, policy, evidence handling and persistence. [Regression tests](backend/tests) exercise the boundaries.
- [Data](data) contains demonstration inputs. [Scripts](scripts) build fixtures, start the application and run evaluation tools.
- [Documentation](docs) contains the [scope](docs/PRODUCT_SCOPE.md), [integration guide](docs/INTEGRATION_CANDIDATE.md) and [known limitations](docs/KNOWN_LIMITATIONS.md).

## What remains

The next speech milestone is a consented, multilingual human pilot with physical microphone checks and separate word and character error reporting. Independent evaluation and operational deployment review remain separate. The prototype does not dispatch real agency services or establish that a reported repair occurred in the field.

## Team VOX4RA

**Nidhi** led the team and worked on backend and AI. **Arati** worked on frontend and user experience. **Samruddhi** worked on the backend. **Shreya** worked on multilingual support, accessibility and documentation. See the [contributor record](docs/CONTRIBUTOR_INTEGRATION_MATRIX.md) and [third-party notices](THIRD_PARTY_NOTICES.md).

Follow [CONTRIBUTING.md](CONTRIBUTING.md) and the [repository guidelines](docs/CONTRIBUTING.md). Project-wide licensing is pending rights-holder authorization. There is no root `LICENSE`. The [license proposal](LICENSE_PROPOSAL.md) is a proposal only.
