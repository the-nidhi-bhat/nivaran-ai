# Langfuse judge trace setup

Langfuse Hobby is free and requires no credit card.

## User actions

1. Open https://langfuse.com/cloud and create or sign in to a Langfuse account.
2. Create a project for NIVARAN synthetic demonstration traces.
3. Open project settings and create API keys.
4. Set these shell variables before starting the backend:

```powershell
$env:LANGFUSE_PUBLIC_KEY = "pk-lf-<public-key>"
$env:LANGFUSE_SECRET_KEY = "sk-lf-<secret-key>"
$env:LANGFUSE_BASE_URL = "https://cloud.langfuse.com"
$env:LANGFUSE_TRACE_PUBLIC = "1"
```

5. Start the backend and run:

```powershell
$env:PYTHONPATH = "backend"
py -3.11 -u scripts\emit_synthetic_observability_trace.py
```

6. Open the generated trace in the Langfuse project.
7. Enable public sharing only for the synthetic trace, not the project or unrelated traces.
8. Verify the public link in a browser session that is signed out.

Never place keys in source code, ordinary chat, screenshots or the QA browser.
