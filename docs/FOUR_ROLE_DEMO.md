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

## Local candidate restart on the provisioned Windows machine

Use the following only for the 15 December demo database. For a fresh clone follow README setup and provisioning instead. Stop any previous demo on these ports first. In PowerShell from the repository root run

```powershell
if (!(Test-Path data/rc-dec15.sqlite3)) { throw "Use README provisioning for a new installation." }
$env:NIVARAN_LLM_PROVIDER = "none"
$env:NIVARAN_USE_E5 = "0"
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
$env:NATIONAL_DB_PATH = $null
$env:NIVARAN_AUTH_BOOTSTRAP_TOKEN = $null
$env:NIVARAN_PRIVATE_EVIDENCE_DIR = "$PWD/.acceptance-private/rc-evidence"
./scripts/start_dev.ps1 -FrontendPort 3302 -BackendPort 8302 -DbPath "$PWD/data/rc-dec15.sqlite3"
```

Open [the local portal](http://127.0.0.1:3302) after startup. The production build uses the same ports. For a private local password lookup use `./scripts/Get-DemoCredentials.ps1 -ShowPasswords` under the provisioning Windows account. Keep that terminal off screen during the demo. Sign in using separate profiles and follow the receipt workflow above. Use synthetic content only. See the [acceptance matrix](TEST_REPORT.md#portal-acceptance-matrix-15-december-2026).

## Windows owner review on 15 December 2026

For the existing provisioned Windows checkout, use PowerShell from the repository root. Run only when the development ports are free.

```powershell
powershell -NoProfile -File .\scripts\Start-LocalReview.ps1
```

Keep that terminal open. The launcher uses Next.js development mode on http://127.0.0.1:3320 and FastAPI on http://127.0.0.1:8320. Select **Explore the four-role demo**, choose a role, press **Use demo username** and supply the host-issued password. Sign out between roles. Never share the credential output. The login endpoint enforces throttling. Wait if it returns 429. No passwords are shipped with the application.

The Windows host also has a separate geographic review copy at http://127.0.0.1:3321/register with API port 8321. Its source is a snapshot of the main frontend and its geography comes from the read-only handoff. Both configurations use the existing synthetic account database. Do not enter real information. For a single-server restart using that geography instead, append `-National` to the command above. The switch checks the approved hash before startup. The new combined launcher was syntax checked. The two running configurations were started separately using the local review scripts.

The approved sibling resource is `../nivaran-ai-v4-preparation/data/handoff/nivaran_geographic_handoff_v2.db`. Its SHA-256 is `c09502915ec2c572b2f6e56b374778cc9fc78090d23a6bbda12fc5c7afdf197e`. The project source register describes an LGD mirror snapshot. Keep it outside Git. The 28 states, 8 Union Territories and 790 districts are reference coverage only. No operational assignments were added. District-level municipalities can be selected without a subdistrict where the records have no subdistrict parent.

### Owner review on the provisioned Windows laptop

Use the existing local launcher above. Choose **Sign In**, choose a portal, then **Use demo username**. In the project folder, double-click **Demo-Access.cmd**. Choose the matching role and hold the reveal button privately. Enter the password in the browser. Release the button and close the helper before sharing your screen. The helper needs the provisioning Windows account, the existing DPAPI vault and the loopback synthetic service. It does not change or reset credentials. The sign-in API still authenticates the account and determines permissions.

Choose **Sign Up** and **Fill sample details** for a new synthetic citizen. Use a fresh test password. Submitting creates an account in the local database. Start at **Report a grievance** to return to filing after registration. For staff, use an authorized administrator and the staff provisioning screen. Staff roles cannot register through the citizen form.

The Learning Centre lists external public websites. They open separately and receive no case payload from NIVARAN. The photo source register is in frontend/public/civic/credits.txt.
