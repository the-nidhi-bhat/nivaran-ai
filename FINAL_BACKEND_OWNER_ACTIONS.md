# Backend owner action — private Langfuse receipt

1. In the original [EU](https://cloud.langfuse.com) or [US](https://us.cloud.langfuse.com) Langfuse project, open Settings → API Keys. Revoke the exposed key pair and create a replacement. Only a project administrator can do this. Use existing free access. Keep the new secret out of chat, history and source control.
2. After confirming revocation, run the following in PowerShell from the repository root. Enter the project origin and fresh keys at the prompts. The keys are masked.

~~~powershell
.\scripts\Complete-BackendAcceptance.ps1 -RotatedLangfuse -Steps historical,smoke,replay
~~~

This checks the two historical IDs, verifies a fresh private smoke observation and verifies 12 sanitized application events under one replay trace. Old IDs may remain unavailable. A flush alone does not verify receipt. Check the smoke and replay results in `test-results/backend-acceptance/acceptance.md` and the receipt details in `acceptance.json`. Leave failures to engineering.

No Gemini or E5 rerun, billing, public sharing or independent evaluation is required for this check.
