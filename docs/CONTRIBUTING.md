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

Use the repository's existing environments where possible. From PowerShell
at the repository root:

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
