# Contributing

NIVARAN AI is a synthetic-data hackathon prototype. Keep changes small,
evidence-based, and compatible with the existing `/api/...` contract.

## Before changing code

1. Read the [product scope](PRODUCT_SCOPE.md), [API contract](API_CONTRACT.md),
   [security and trust model](SECURITY_AND_TRUST.md), and
   [Code of Conduct](../CODE_OF_CONDUCT.md).
2. Check the current repository state and open issues. Do not copy data,
   credentials, recordings, or private evidence from another environment.
3. Use only the Category Master for protected flags, identity-hiding,
   auto-resolution eligibility, SLAs, and department mapping. Do not hardcode
   protected IDs as authorization policy.

## Safe contribution boundaries

- Preserve genuine Git history; use a feature branch and a pull request to
  `main`. Do not push directly to protected `main`, bypass required checks,
  force-push shared branches, or rewrite contributor history.
- Do not change API paths or request/response semantics unless all consumers,
  tests, and the canonical contract are intentionally updated together.
- Use synthetic Nanded demonstration records only. Do not send mock contacts,
  webhook identifiers, email, or WhatsApp messages externally.
- `POST /api/grievances` creates a server draft; the citizen's `/confirm`
  action is required. An offline IndexedDB draft is not a server submission.
- Keep raw PII out of cloud model requests, logs, embeddings, and traces. Do
  not log hidden chain-of-thought. A model cannot override deterministic
  policy, human review, or citizen confirmation.
- Never auto-close sensitive or identity-protected cases. Never silently merge
  individual complaints.
- Do not add a paid API or external hosting as a requirement. Optional
  integrations need an offline/manual fallback and placeholder-only
  environment examples.

## Local checks

Mirror CI (`.github/workflows/tests.yml`) from a clean checkout. Use the
Windows `py` launcher with Python 3.11 (`py -3.11 --version`); CI runs
3.12 on Ubuntu, and 3.11 is the verified local convention for this
repository (there is no committed `.venv`; do not assume one exists).
From PowerShell at the repository root:

```powershell
# 1. Install backend test dependencies (as CI does).
py -3.11 -m pip install -r backend\requirements.txt

# Validate original synthetic data and join keys (as in CI).
py -3.11 scripts/check_data.py

# 2. Build the CI synthetic geography fixture in TEMP by extracting the
#    exact fixture script from .github/workflows/tests.yml.
$fixtureDir = Join-Path $env:TEMP "nivaran-ci-fixture"
New-Item -ItemType Directory -Force $fixtureDir | Out-Null
$fixturePath = Join-Path $fixtureDir "ci-geography.sqlite3"
$yml = Get-Content .github\workflows\tests.yml -Raw
$start = $yml.IndexOf("<<'PY'") + 6
$end = $yml.IndexOf("`n          PY", $start)
$script = $yml.Substring($start, $end - $start)
$lines = $script -split "`n" | ForEach-Object {
  if ($_.StartsWith("          ")) { $_.Substring(10) } else { $_ }
}
$env:CI_FIXTURE_PATH = $fixturePath
$code = ($lines -join "`n").Replace(
  '".ci-geography.sqlite3"',
  "__import__('os').environ['CI_FIXTURE_PATH']"
)
$builderPath = Join-Path $fixtureDir "build_ci_fixture.py"
Set-Content -Path $builderPath -Value $code -Encoding utf8
py -3.11 $builderPath

# 3. Geography tests run WITHOUT the NATIONAL_DB_PATH override
#    (synthetic demo snapshot mode), exactly as in CI.
$env:PYTHONPATH = "backend"
Remove-Item Env:NATIONAL_DB_PATH -ErrorAction SilentlyContinue
py -3.11 -m pytest backend\tests\test_geography.py -q

# 4. Main suite runs WITH the CI fixture and offline provider settings.
$env:NATIONAL_DB_PATH = $fixturePath
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:OMP_NUM_THREADS = "2"
$env:MKL_NUM_THREADS = "2"
py -3.11 -m pytest backend\tests --ignore=backend\tests\test_geography.py -q

# Honest data audit (as in CI, after the main suite).
py -3.11 evals/data_audit.py
```

Frontend checks remain separate:

```powershell
Push-Location frontend
npm run lint
npm run typecheck
npm run build
Pop-Location
```

For browser work, use the isolated synthetic acceptance runner documented in
the [root README](../README.md) and [test report](TEST_REPORT.md). Include
screenshots only when they use synthetic fixtures and do not expose tokens,
private evidence, or credentials.

## Pull requests and licensing

Use the repository pull-request template. List every exact validation command
and its observed result; say why a relevant check was not run. Update the API
contract for intentional API changes and document behavior that is still
pending or blocked.

There is currently no root `LICENSE`. The MIT text in
[`LICENSE_PROPOSAL.md`](../LICENSE_PROPOSAL.md) is not authorization. Do not
add an MIT badge, license header, or license grant until the rights holders
and applicable competition/third-party terms are confirmed.
