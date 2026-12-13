# Four-role local demonstration

Use the [Windows setup](../README.md#run-locally-on-windows) with PowerShell 7,
a fresh local database and the bundled synthetic geography. Leave NATIONAL_DB_PATH
unset. Keep the generated bootstrap token in the starting shell while provisioning.
The provisioner prompts privately for four distinct passwords of 12–128 characters.
Keep these in a local password manager. Remove the bootstrap variable after setup.
Do not distribute the database, session tokens or uploaded evidence.

Open http://localhost:3000 and select a portal. Use separate browser profiles
for the roles. A portal choice explains the task. The API session determines access.

| Portal | Synthetic username | First task |
|---|---|---|
| Citizen | demo-citizen | Report a leaking water pipe. Review the incident location and category, save a server draft and explicitly confirm it. |
| Officer | demo-officer | Open Work Orders, select the case by its receipt ID and claim it. Record synthetic evidence and submit a completion assertion. |
| Regional administrator | demo-regional-admin | Check deadline risks, review the case and inspect department assignment. Use Staff Provisioning for authorized direct reports. |
| Auditor | demo-auditor | Use Audit Explorer and Trust Trail to follow the ID, check the policy reason and distinguish a completion assertion from a citizen verdict. |

For the report choose Nanded demo district, Hadgaon demo subdistrict and Demo village.
Use Pipeline leakage so the Water Supply officer can see it. The local provisioner
uses NANDED-DEMO. The browser suite uses an independent test snapshot with D001
and an out-of-scope D002. Never mix records or codes across snapshots.

As the citizen, dispute the first assertion and explain what remains wrong.
As the officer use Human review to approve corrective work, submit new evidence
and record a second assertion. Verify that the citizen sees the new evidence.
Only confirm a fix for the synthetic success scenario. Check the same case ID,
two different work orders and final CLOSED state as auditor. For protected review,
the isolated officer test provisions a separate delegated reviewer. Ordinary
department membership does not grant that authority.

Registration creates citizens only. The one-time bootstrap creates the first
regional administrator. Subsequent staff issuance requires a delegated role,
available capacity and matching jurisdiction. The demo administrator is delegated
officer and auditor provisioning only.

## Repeatable acceptance

After dependency installation, stop other local Next builds and free ports
3100 and 8124. Install Chromium once if it is absent.

```powershell
Push-Location frontend
npx playwright install chromium
Pop-Location
./scripts/run_v4_acceptance.ps1 -RestoreStandardRuntime
```

The runner builds for the fixture API, launches Next on loopback, seeds fresh
FastAPI instances per suite and saves run-summary.json, screenshots and axe
findings under reports/acceptance-run. The officer checks run as a separate
Node script. The optional restore switch rebuilds using the previous API setting.
For a focused rerun use -Suites phase1,accessibility. Use -ReuseBuild only if
the existing build targets port 8124 and the UI has not changed. Browser input
files under test-results contain disposable passwords. Keep this directory private.

## Backup and recovery drill

Stop writers. Choose unused destination paths. From the repository root run

```powershell
./scripts/backup_db.ps1 -Source data/nivaran-dev.sqlite3 -Destination backups/demo.sqlite3
./scripts/restore_db.ps1 -Backup backups/demo.sqlite3 -Destination data/demo-restored.sqlite3
Get-FileHash backups/demo.sqlite3,data/demo-restored.sqlite3
```

The scripts check SQLite integrity and copy a snapshot. Restoring to an existing
database replaces its contents. Validate a separate copy before switching the
development server's DbPath. The SQLite snapshot excludes private evidence files.
Back up the matching private evidence directory separately while stopped and
restore it under the same access controls. The default is .nivaran-private beside
the database unless NIVARAN_PRIVATE_EVIDENCE_DIR is set.

## Browser evidence

Open the [landing page capture](demo-evidence/portals/landing.png) and
[axe results](demo-evidence/portals/axe-accessibility.json). The screenshots
show synthetic browser fixtures, which use different names from the local
provisioner.

| Portal | Desktop | Mobile |
|---|---|---|
| Citizen | [1280 px](demo-evidence/portals/citizen.png) | [390 px](demo-evidence/portals/citizen-mobile.png) |
| Officer | [1280 px](demo-evidence/portals/officer.png) | [390 px](demo-evidence/portals/officer-mobile.png) |
| Regional administrator | [1280 px](demo-evidence/portals/regional-admin.png) | [390 px](demo-evidence/portals/regional-admin-mobile.png) |
| Auditor | [1280 px](demo-evidence/portals/auditor.png) | [390 px](demo-evidence/portals/auditor-mobile.png) |
