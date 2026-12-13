# Backend owner actions

1. **Rotate the exposed Langfuse secret now.** Only a project administrator can revoke it. In the original [EU](https://cloud.langfuse.com) or [US](https://us.cloud.langfuse.com) project, open Settings → API Keys, revoke the exposed pair, and create a fresh pair. Confirm the old pair is inactive. Keep the new secret private. Use only existing free access. Without rotation skip Langfuse and leave receipt unverified.
2. **Check the unbilled Gemini project.** Only the account holder can authorize quota use. In [AI Studio](https://aistudio.google.com/usage) check the existing project's available limits. Use its [key](https://aistudio.google.com/apikey) only if free quota is available. No billing or account switching. If exhausted, wait for the project reset. Saved rows survive the pause.
3. **Free memory.** In Windows Task Manager → Performance → Memory, save your work and close personal apps until Available exceeds 4 GiB with headroom. This is free. Otherwise live E5, hybrid and grouping remain blocked.
4. **Authorize the private run.** In PowerShell 7 at the repository root run the command below. Confirm rotation and free quota only if true. Enter the project origin and new keys at the prompts. Keys are masked. No public sharing or paid services are requested.

~~~powershell
.\scripts\Complete-BackendAcceptance.ps1 -Owner
~~~

Look for the gate summary in `test-results/backend-acceptance/acceptance.md` and machine evidence in `acceptance.json` beside it. Successful private verification requires a matching smoke span and all 12 replay events. The Gemini run prioritizes the unfinished suffix then fills any missing individual records, up to 90 reviewed examples. On quota exhaustion use the same command after reset. Leave failed technical gates to engineering. A successful run does not approve release.

If the organizer requires public evidence, explicit owner approval is separate. Only a verified, inspected synthetic replay may be shared using the Langfuse trace Share control. Otherwise leave sharing off. This requires no purchase and keeps the public evidence gate pending.
