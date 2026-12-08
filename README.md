# NIVARAN AI — Every Voice Deserves Resolution

**HackFusion 4.0 · Team vOX4RA · Integrated local demonstration**

> NIVARAN tracks a complaint from a citizen-confirmed draft through officer evidence, corrective work and fresh citizen verification. Four role-specific portals use a local FastAPI service and SQLite. All demonstration grievances are synthetic.

## Scope: Nanded now; district-configurable for later expansion

The three organizer-supplied CSVs are **not all-India grievance data**. They contain a synthetic district-level illustration covering 16 named talukas in the Nanded area of Maharashtra: 30 grievance category/subcategory rows, 800 sample historical grievances and 20 mock departments. Use that exact demo region for truthful screenshots and evaluation. The technical architecture does not depend on Nanded-specific conditionals: additional regions would require approved new datasets, jurisdiction policy, SLAs, languages, and service integrations. No production government routing is implied. See [Scope](docs/PRODUCT_SCOPE.md).

## Integrated capabilities

| Capability | Current state | What it does |
|---|---|---|
| Category master + directory | **WORKING** | Loads the three supplied CSVs into SQLite; validates category and department join IDs |
| Citizen draft / confirmation | **WORKING** | Real persisted draft, private tracking token, confirm-before-routing |
| Policy and protected handling | **WORKING** | Deterministic safety flags from dataset; never auto-close sensitive cases |
| Mock routing / work orders | **WORKING** | Creates persisted mock work orders, local audit events; **no real messages** |
| ProofLock baseline | **WORKING** | Blocks early close; requires officer completion assertion + citizen confirmation; disputes reopen |
| Officer case queue | **BROWSER VERIFIED** | Officer login, scoped queue, assignment, evidence upload and corrective work |
| RootCause Radar | **BASELINE** | Human-review candidates combine multilingual semantic similarity, validated geography, category and time; tiny synthetic controls are not validated duplicate accuracy |
| SLA Rescue | **BASELINE** | Explainable, jurisdiction-scoped deterministic risk heuristic and idempotent scan; not trained or calibrated |
| Case Memory | **BASELINE** | Shared E5/BM25 hybrid retrieval with protected-record exclusion; BM25 fallback is explicit and development thresholds are not production-calibrated |
| NIVARAN Setu | **BASIC** | Cached PWA shell for production builds and IndexedDB **text draft** save/resume; manual confirmation after reconnection; no encrypted offline audio |
| NIVARAN Saathi | **BROWSER VERIFIED** | Consented assistance creates an owner-only server draft; citizen confirmation remains required |
| Three-language access | **PARTIAL** | English/Hindi/Marathi core strings and language picker; end-to-end translation QA needed |
| Multilingual voice and speech | **PARTIAL** | Consent-based `/api/voice/transcribe` uses cached local faster-whisper with editable output and manual fallback; human WER/CER remains unmeasured pending consented recordings or a successful licensed sample run |
| LangGraph / external observability | **PARTIAL** | Durable LangGraph workflow, sanitized local traces, correlated confirmation and feedback, and optional private Langfuse export are implemented. Signed-out public trace access remains unverified |
| Image proof analysis / nationwide deployment | **NOT CONNECTED** | Research and future design, never presented as verified capability |

**Three mandatory demo scenarios:** (1) routine case with allowed workflow and ProofLock, (2) protected sensitive case forced to human review, (3) duplicate/likely-SLA-breach scenario with individual ticket IDs. Observability live link must be added before final submission. Consult the event portal for exact selection-stage requirements.

## Project layout

```text
NIVARAN-AI/
├── frontend/                 # Next.js: landing, citizen, track, officer, Saathi, Setu
│   ├── app/                  # App Router pages
│   ├── components/           # Small reusable citizen, shared & officer modules
│   ├── lib/                  # API client, i18n and IndexedDB helpers
│   ├── messages/             # en/hi/mr translations
│   └── public/               # PWA shell + manifest (production build)
├── backend/
│   ├── app/                  # Existing tested FastAPI mock server + safe baseline insights
│   ├── tests/                # Policy, API and CSV join tests
│   └── schema.sql            # SQLite demo schema
├── data/                     # ALL THREE original synthetic CSV files + source notes
├── docs/                     # Workflows, contracts, limitations, integration roadmap
├── diagrams/                 # Mermaid source diagrams
├── research/                 # Verified paper links and claims-to-evidence mapping
├── evals/                    # Sample data auditing & honest evaluation templates
├── reference/                # Organizer guide PDF, website problem statement excerpt
├── scripts/                  # Windows/Linux help scripts
├── .github/                  # CI and PR template
├── AGENTS.md                 # Shared rules for OpenCode/Codex/teammates
└── .env.example              # Variable names only; no API keys
```

## Start the backend (Windows PowerShell)

From the root of the cloned project:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt -c backend/constraints-win311-cpu.txt
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = (python -c "import secrets; print(secrets.token_urlsafe(48))")
python -m uvicorn app.main:app --app-dir backend --reload
```

- Backend: `http://127.0.0.1:8000/health`
- Swagger: `http://127.0.0.1:8000/docs`
- Legacy fallback web demo: `http://127.0.0.1:8000/`

The bootstrap token is a one-time secret for provisioning the initial regional administrator through `POST /api/auth/bootstrap-admin`. It has no default and must not be committed or logged. See [the API contract](docs/API_CONTRACT.md) for the request format and scoped staff provisioning rules.

The Windows x64 CPU/Python 3.11 constraints are platform-specific; use the
unpinned manifest only for other environments until their dependency sets are
separately resolved.


## Geographic reference asset

The frozen geographic SQLite database is a separate external asset, not part of
the backend package or Git repository. The expected handoff file is
408,752,128 bytes; this size refers to the geographic database, **not** to the
standalone backend package. Configure its absolute path through
`NATIONAL_DB_PATH` before starting the backend. The backend opens this reference
database read-only; do not copy it into the source tree or package archive.

```powershell
$env:NATIONAL_DB_PATH = 'C:\path\to\nivaran_geographic_handoff_v2.db'
```

## Start the Next.js frontend (second terminal)

```powershell
cd frontend
copy .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`. This UI talks to the local FastAPI server (`NEXT_PUBLIC_NIVARAN_API_BASE`).

## Local AI demonstration modes

The standard demonstration is deterministic and does not imply live model
inference:

```powershell
$env:NIVARAN_LLM_PROVIDER = "none"
python -m uvicorn app.main:app --app-dir backend --reload
```

For genuine cached 0.5B local inference on a machine with at least 4 GiB
available RAM:

```powershell
$env:NIVARAN_LLM_PROVIDER = "local"
$env:NIVARAN_LLM_MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
$env:NIVARAN_LLM_TIMEOUT = "30"
$env:NIVARAN_LLM_MAX_TOKENS = "192"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
python -m uvicorn app.main:app --app-dir backend --reload
```

Do not enable local inference below the 4 GiB available-RAM gate. Model
advisories remain non-authoritative; the Category Master, deterministic Policy
Gate and citizen confirmation remain authoritative. The UI must display fallback
or unavailable mode honestly rather than labeling fallback as model inference.

The app's service worker registers in a **production build** (`npm run build` then `npm start`), not `npm run dev`. For an offline demo, load the app online once and **test a previously visited cached page** in an eligible browser. Offline drafts are local text only, not submitted tickets. Never pretend that `navigator.onLine` guarantees server availability.

## Run backend tests and synthetic data audit

```powershell
$env:PYTHONPATH = "backend"
python -m pytest backend/tests -q
python evals/data_audit.py
python evals/time_holdout.py
```

Linux/macOS substitute `PYTHONPATH=backend python -m pytest backend/tests -q`.

### Test the complete routine path

1. At `/citizen`, select demo category `C028` and submit a text draft, then **confirm** it.
2. Open the receipt in the owning account. Anonymous tracking uses the private receipt token.
3. Use an authenticated, explicitly provisioned officer or regional administrator session to load only its authorized queue. Staff provisioning and portal login have been exercised in Chromium.
4. Attempt citizen `Yes, fixed` before work completion: ProofLock refuses.
5. Officer records a meaningful work-completion **assertion** (not independently verified repair proof).
6. Citizen confirms fixed; only an eligible routine case closes. A citizen dispute instead reopens.
7. Repeat with `C017` to see protected human-only handling; no auto-close.
8. Create two `C003` complaints from the same broad locality and see a *candidate* incident group in the officer panel. Use the explicitly labeled simulated-clock API `/api/officer/insights?simulate_days_ahead=4` only for testing due warnings.

## Read before changing code

- [`docs/PRODUCT_SCOPE.md`](docs/PRODUCT_SCOPE.md): region, features and success criteria.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md): system design + components.
- [`docs/API_CONTRACT.md`](docs/API_CONTRACT.md): actual paths and DTOs: **existing `/api` prefix is canonical**.
- [`docs/SECURITY_AND_TRUST.md`](docs/SECURITY_AND_TRUST.md): mandatory policy and privacy restrictions.
- [`docs/IMPLEMENTATION_ROADMAP.md`](docs/IMPLEMENTATION_ROADMAP.md): the order of integration stages.
- [`docs/CONTRIBUTING.md`](docs/CONTRIBUTING.md): Git branch / PR standards for any coding assistant.
- [`research/RESEARCH_EVIDENCE.md`](research/RESEARCH_EVIDENCE.md): published evidence supporting accessibility decisions.

## Repository boundaries

The **private `NIVARAN-TEAM-VAULT` Obsidian repo remains separate**. It contains internal planning and teammate-specific notes and should not be copied into the public code repository. This package contains only team-shareable product specifications and reference sources. No `.git` folder is included so it can be extracted **directly into your existing cloned code repo**. Inspect changes before committing; do not replace newer work on remote branches.

## Release evidence

The integrated browser rehearsal covered a new complaint, two officer repairs, two PDF uploads, owner-only downloads, rejection under the original grievance ID and fresh citizen verification. Regional administration, auditor restrictions, Setu retry and Saathi draft preparation have separate browser evidence. The local demo database and credential vault stay outside Git.

- [Execution ledger](EXECUTION_LEDGER.md)
- [Release acceptance matrix](docs/V4_MASTER_ACCEPTANCE_MATRIX.md)
- [Six-slide handover and timed English narration](docs/V4_PPT_EVIDENCE_HANDOVER.md)
- [Private Langfuse setup](docs/LANGFUSE_SETUP.md)
- [Consented human voice evaluation](docs/HUMAN_VOICE_PROTOCOL.md)

Live model acceptance, public observability, independent scoring and publication are subject to the gates in the matrix.
