# Observability and privacy-safe trace publication

Date: 2026-12-02
Owner of the AI trace code: Nidhi (`backend/app/observability/trace.py`,
`backend/app/agents/langgraph_orchestration.py`)
Backend owner for any hosted trace endpoint: Samruddhi

## What exists today

- `TrustTrail` records **allowlisted, structured** events only. Raw complaint text,
  citizen tokens, transcripts, hidden reasoning and arbitrary dictionaries are
  dropped before storage (`trace.py:31-49`, `:140-154`).
- `thread_id` is sanitized: bounded charset/length and credential-marker checks;
  a token-like value becomes `[redacted]` (`trace.py:74-89`).
- `safe_payload()` computes `contains_pii` by scanning the already-sanitized events
  and sets `contains_pii_scanned: True`; it no longer hardcodes a false claim
  (`trace.py:181-196`).
- `verify_sanitized()` checks **both** top-level payload keys and every event key,
  rejects over-long strings/lists, and rejects a non-sanitized `thread_id`
  (`trace.py:208-232`).
- The allowlist is aligned with `_SAFE_AUDIT_KEYS` in
  `langgraph_orchestration.py`, so structured policy reasons and outcomes survive:
  `reason_code`, `abstention_reason`, `outcome`, `actor`, `count`, `margin`,
  `protected_override`, `human_review_required`, `auto_close_rule`,
  `auto_close_allowed`, category IDs, `is_protected`, `sensitive`,
  `identity_hiding`, `auto_resolution_allowed`, `reason`, `mode`,
  `protected_records_excluded_at_index`, etc.
- `run_graph()` exports a sanitized JSON trace when `NIVARAN_TRACE_DIR` is set and
  returns `trace_id` plus `trace_saved` (`langgraph_orchestration.py:687-705`).
  A failed write does not trigger a second filing.
- No external account, network call, Langfuse SDK or hosted service is used. The
  backend has **no** `POST /api/observability/traces` route today, despite the
  handoff contract name; do not claim one exists.

Verified locally on 2026-12-02:

```
thread_id: [redacted]
event_keys: ['action','node','outcome','reason','reason_code','seq','trace_id','ts']
contains_pii: False scanned: True
verify_clean: True
verify_planted: False
```

This proves a token-like `thread_id` is redacted, a planted `raw_description` is
dropped from the event, structured `reason_code`/`outcome` survive, and a planted
top-level raw key is rejected by `verify_sanitized()`.

## Producing a local artifact

```powershell
$env:PYTHONPATH = "backend"
$env:NIVARAN_TRACE_DIR = "C:\Users\theni\AppData\Local\Temp\nivaran-traces"
C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe test_m3.py
```

The graph result contains `trace_id` and `trace_saved`; the file is
`$env:NIVARAN_TRACE_DIR\<trace_id>.json`. Inspect it before sharing:

```powershell
C:\Users\theni\AppData\Local\Programs\Python\Python311\python.exe -c "import json,sys; from app.observability.trace import TrustTrail; p=json.load(open(sys.argv[1],encoding='utf-8')); print('verify:',TrustTrail.verify_sanitized(p)); print('contains_pii:',p['contains_pii'])" "C:\path\to\trace.json"
```

## Zero-cost externally accessible options (not executed)

The repository is **private** (`the-nidhi-bhat/nivaran-ai`), and no public trace
endpoint exists. The following methods are documented but were **not** executed
because publishing any trace requires explicit authorization.

### Option 1 — public GitHub Gist (recommended for a hackathon demo)

Preconditions: `verify_sanitized(payload) == True`, `contains_pii == False`, manual
read-through, and no protected/sensitive case, raw complaint text, token, phone,
email or identity detail. A gist is publicly readable by anyone with the link.

```powershell
# after verifying the JSON file
gh gist create --public --desc "NIVARAN sanitized AI trace" "C:\path\to\trace.json"
```

`gh` is authenticated as `the-nidhi-bhat` on this machine (verified 2026-12-02).
The command returns the gist URL; that URL is the read-only artifact. Delete with
`gh gist delete <gist-id>`. Do not create the gist until the user authorizes the
specific file.

### Option 2 — sanitized artifact in a public repository / Pages

Commit only the verified JSON under `docs/traces/` in a repository that is
intentionally public, then link the raw GitHub URL. The current repo is private, so
this is **not available without changing repository visibility** — do not change it
as part of this sprint.

### Option 3 — local-only (current state)

A `file://` path or a localhost server is not externally accessible. Do not describe
it as a public link.

### Rejected for this sprint

Tunnels (ngrok/cloudflared) add a third-party exposure surface and an ephemeral URL;
no hosted Langfuse account or paid service is used. If one is ever used, it must be
documented with the exact retention and access model.

## Status

- Sanitized local export: **working**.
- Public trace endpoint: **not implemented** (backend-owned, no route).
- Externally accessible link: **not created**; publication method documented above
  and awaiting explicit authorization. No anonymous-access claim has been tested.
