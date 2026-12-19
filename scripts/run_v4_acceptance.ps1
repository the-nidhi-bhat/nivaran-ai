param(
    [switch]$RestoreStandardRuntime,
    [switch]$ReuseBuild,
    [ValidateSet("phase1","lifecycle","citizen-phase2","citizen-preview","regional","auditor","accessibility","officer")]
    [string[]]$Suites
)

$ErrorActionPreference = "Stop"
$environmentNames = @(
    "NEXT_PUBLIC_NIVARAN_API_BASE",
    "E2E_BASE_URL",
    "E2E_API_URL",
    "PHASE1_FIXTURE",
    "PLAYWRIGHT_BROWSERS_PATH",
    "NIVARAN_USE_E5",
    "NIVARAN_LLM_PROVIDER",
    "HF_HUB_OFFLINE",
    "TRANSFORMERS_OFFLINE"
)
$script:initialEnvironment = @{}
foreach ($name in $environmentNames) {
    $script:initialEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
}
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$frontend = Join-Path $root "frontend"
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
$runId = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + [guid]::NewGuid().ToString("N").Substring(0, 8)
$reportRoot = Join-Path $root ("reports\acceptance-run\run-" + $runId)
$initialLocation = Get-Location
$frontendProcess = $null
$script:fixture = $null
$script:currentSuite = "setup"
$script:runResults = @()

New-Item -ItemType Directory -Force -Path $reportRoot | Out-Null

function Start-Fixture {
    $suiteRoot = Join-Path -Path $reportRoot -ChildPath ([string]$script:currentSuite)
    New-Item -ItemType Directory -Force -Path $suiteRoot | Out-Null
    $fixtureOut = Join-Path $suiteRoot "fixture.stdout.log"
    $fixtureErr = Join-Path $suiteRoot "fixture.stderr.log"
    $fixtureScript = Join-Path $frontend "e2e\officer-v4\serve_fixture.py"
    $fixture = Start-Process -PassThru -FilePath $venvPython `
        -ArgumentList ('"' + $fixtureScript + '"') `
        -WorkingDirectory $root -WindowStyle Hidden `
        -RedirectStandardOutput $fixtureOut -RedirectStandardError $fixtureErr
    $script:fixture = $fixture
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline -and !$fixture.HasExited) {
        Start-Sleep -Milliseconds 400
        $match = [regex]::Match(([string]::Empty + (Get-Content $fixtureOut -Raw)), "Browser fixture input:\s*(.+)")
        if (!$match.Success) { continue }
        try {
            Invoke-WebRequest "$env:E2E_API_URL/health" -UseBasicParsing -TimeoutSec 2 | Out-Null
        } catch { continue }
        if (!$fixture.HasExited) {
            return (Resolve-Path -LiteralPath $match.Groups[1].Value.Trim()).Path
        }
    }
    throw "Fixture startup failed. See $fixtureErr"
}

function Stop-Fixture {
    if ($script:fixture -and !$script:fixture.HasExited) {
        $script:fixture.Kill($true)
        $script:fixture.WaitForExit()
    }
}

try {
    if ($PSVersionTable.PSVersion.Major -lt 7) { throw "Use PowerShell 7 (pwsh)." }
    foreach ($port in 8124,3100) {
        $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, $port)
        try { $listener.Start() } finally { $listener.Stop() }
    }
    Set-Location $frontend

    $env:NEXT_PUBLIC_NIVARAN_API_BASE = "http://127.0.0.1:8124"
    $cache = Join-Path $HOME "AppData/Local/ms-playwright"
    if (!$env:PLAYWRIGHT_BROWSERS_PATH -and (Test-Path $cache)) { $env:PLAYWRIGHT_BROWSERS_PATH = $cache }
    $env:NIVARAN_USE_E5 = "0"
    $env:NIVARAN_LLM_PROVIDER = "none"
    $env:HF_HUB_OFFLINE = "1"
    $env:TRANSFORMERS_OFFLINE = "1"
    if (!$ReuseBuild) { npm run build }
    if (!$ReuseBuild -and $LASTEXITCODE -ne 0) { throw "Fixture-aligned frontend build failed." }

    $nextCli = Join-Path $frontend "node_modules\next\dist\bin\next"
    $frontendProcess = Start-Process -PassThru -FilePath "node.exe" `
        -ArgumentList ('"' + $nextCli + '"',"start","-H","127.0.0.1","-p","3100") `
        -WorkingDirectory $frontend -WindowStyle Hidden

    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        try {
            Invoke-WebRequest -Uri "http://127.0.0.1:3100/" -UseBasicParsing -TimeoutSec 2 | Out-Null
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }

    if ($frontendProcess.HasExited -or (Get-Date) -ge $deadline) { throw "Frontend unavailable" }
    $env:E2E_BASE_URL = "http://127.0.0.1:3100"
    $env:E2E_API_URL = "http://127.0.0.1:8124"
    $suiteGroups = @(
        [pscustomobject]@{ Name = "lifecycle"; Spec = "e2e/lifecycle.spec.ts" },
        [pscustomobject]@{ Name = "phase1"; Spec = "e2e/phase1-account-geography.spec.ts" },
        [pscustomobject]@{ Name = "citizen-phase2"; Spec = "e2e/citizen-phase2.spec.ts" },
        [pscustomobject]@{ Name = "citizen-preview"; Spec = "e2e/citizen-preview.spec.ts" },
        [pscustomobject]@{ Name = "regional"; Spec = "e2e/regional-admin.spec.ts" },
        [pscustomobject]@{ Name = "auditor"; Spec = "e2e/auditor.spec.ts" },
        [pscustomobject]@{ Name = "accessibility"; Spec = "e2e/accessibility.spec.ts" }
    )

    if ($Suites) { $suiteGroups = $suiteGroups | Where-Object { $_.Name -in $Suites } }
    $playwrightExit = 0
    foreach ($suite in $suiteGroups) {
        $suiteName = [string]$suite.Name
        $script:currentSuite = $suiteName
        $fixtureFile = Start-Fixture
        $env:PHASE1_FIXTURE = $fixtureFile
        $suiteArgs = @($suite.Spec)
        node node_modules/@playwright/test/cli.js test @suiteArgs --project chromium --reporter=line
        $groupExit = $LASTEXITCODE
        if ($groupExit -ne 0) {
            $playwrightExit = $groupExit
        }
        $suiteRoot = Join-Path $reportRoot $suiteName
        Copy-Item (Join-Path $frontend "test-results") (Join-Path $suiteRoot "test-results") -Recurse -Force
        $script:runResults += [pscustomobject]@{
            suite = $suiteName
            spec = $suite.Spec
            exit_code = $groupExit
            evidence_path = $suiteRoot
        }
        Stop-Fixture
        Start-Sleep -Seconds 1
    }

    if (!$Suites -or "officer" -in $Suites) {
        $script:currentSuite = "officer"
        $officerFixture = Start-Fixture
        node (Join-Path $frontend "e2e\officer-v4\check.cjs") $officerFixture
        $officerExit = $LASTEXITCODE
        if ($officerExit -ne 0) {
            $playwrightExit = $officerExit
        }
        $officerEvidence = Join-Path (Split-Path $officerFixture -Parent) "screenshots"
        if (Test-Path $officerEvidence) {
            Copy-Item $officerEvidence (Join-Path $reportRoot "officer\screenshots") -Recurse -Force
        }
        $script:runResults += [pscustomobject]@{
            suite = "officer"
            spec = "e2e/officer-v4/check.cjs"
            exit_code = $officerExit
            evidence_path = (Join-Path $reportRoot "officer")
        }
        Stop-Fixture

    }
    $script:runResults | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $reportRoot "run-summary.json") -Encoding UTF8
    Write-Output "Acceptance evidence: $reportRoot"

    if ($playwrightExit -ne 0) {
        throw "Browser acceptance runner failed with exit code $playwrightExit."
    }
}
finally {
    Stop-Fixture
    if ($frontendProcess -and !$frontendProcess.HasExited) {
        $frontendProcess.Kill($true)
        $frontendProcess.WaitForExit()
    }
    Set-Location $initialLocation
    foreach ($name in $environmentNames) {
        $value = $script:initialEnvironment[$name]
        if ($null -eq $value) {
            Remove-Item ("Env:" + $name) -ErrorAction SilentlyContinue
        } else {
            Set-Item ("Env:" + $name) $value
        }
    }

    if ($RestoreStandardRuntime) {
        npm --prefix $frontend run build
        if ($LASTEXITCODE -ne 0) { throw "Restoring the standard production frontend build failed." }
    }
}
