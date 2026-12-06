# Langfuse setup and public-trace verification

Langfuse export is optional. No keys or public trace are configured in this
repository by default. Keep real application traces private; the public-sharing
switch is only honored by an explicitly marked synthetic smoke trace.

## Create and authorize a dedicated project

1. The operator creates/signs into an organization-owned Langfuse Cloud account
   using the organization's approved email and access controls.
2. Create a separate project named for the NIVARAN **synthetic demo**. Do not
   reuse a production or personal project, and do not add real complaint data.
3. In that project's settings, create a project API key pair. Use the `pk-lf-`
   public key, the matching `sk-lf-` secret key, and the cloud host shown for
   that project's region.
4. Configure keys only in the backend process environment. Do not paste either
   key in chat, source control, `.env.example`, screenshots, or the QA browser.
   The following prompts keep the secret out of shell command history:

```powershell
$env:LANGFUSE_PUBLIC_KEY = Read-Host "Langfuse project public key"
$secret = Read-Host "Langfuse project secret key" -AsSecureString
$secretPtr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
try {
    $env:LANGFUSE_SECRET_KEY = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPtr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPtr)
}
$env:LANGFUSE_BASE_URL = "https://cloud.langfuse.com"
$env:LANGFUSE_TRACE_PUBLIC = "0"
```

Replace the base URL with the project region's host if it differs. These keys
authorize the application to ingest into that project; they do not prove that
the application has created a trace.

## Verify real application export privately

1. Start the backend with the dedicated project keys above and
   `LANGFUSE_TRACE_PUBLIC=0`.
2. Run an application operation on synthetic data, for example
   `POST /api/intake/draft` or `GET /api/officer/insights`. The application
   middleware emits a sanitized operation event for instrumented routes.
3. In the Langfuse project, confirm the new event appears and inspect its
   exported fields. It must contain only the trace allowlist; it must not
   contain complaint text, transcripts, audio, bearer/tracking tokens, raw
   evidence, protected identity details, or hidden reasoning.
4. Treat an SDK flush as submission only, not as proof of Langfuse receipt.
   Verify receipt in the project UI. This integration does not yet correlate
   every step of a multi-request case lifecycle into one end-to-end trace.

## Optional public smoke link

Only after private ingestion is verified, use the dedicated synthetic project.
Enable public sharing for a single smoke observation, never for ordinary
application traffic:

```powershell
$env:LANGFUSE_TRACE_PUBLIC = "1"
$env:PYTHONPATH = "backend"
py -3.11 -u scripts\emit_synthetic_observability_trace.py
$env:LANGFUSE_TRACE_PUBLIC = "0"
```

The script reports `EXPORTED` only after the SDK flush completes; it does not
claim a public URL or a full workflow trace. Find the smoke observation in the
project UI, copy its public share link using the trace's sharing control, and
open it in a fresh signed-out/private browser window. Record the resulting URL
only after this test succeeds. No public URL is currently verified.

Keep the environment variable at `0` for all normal service activity. Never
enable global/public sharing on a project containing ordinary case activity.
