param(
    [switch]$RestoreStandardRuntime
)

$ErrorActionPreference = "Stop"
$environmentNames = @(
    "NEXT_PUBLIC_NIVARAN_API_BASE",
    "E2E_BASE_URL",
    "E2E_API_URL",
    "PHASE1_FIXTURE",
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
$venvPython = Join-Path $root ".venv-v4\Scripts\python.exe"
$runId = (Get-Date -Format "yyyyMMdd-HHmmss") + "-" + [guid]::NewGuid().ToString("N").Substring(0, 8)
$reportRoot = Join-Path $root ("reports\acceptance-run\run-" + $runId)
$script:ownedProcessIds = @()
$script:currentSuite = "setup"
$script:runResults = @()

New-Item -ItemType Directory -Force -Path $reportRoot | Out-Null

function Stop-OwnedProcesses {
    foreach ($processId in $script:ownedProcessIds) {
        if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
            Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
        }
    }
    $script:ownedProcessIds = @()
}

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
    $script:ownedProcessIds += $fixture.Id
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        $tcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 8124 -InformationLevel Quiet -WarningAction SilentlyContinue
        if ($tcp) { break }
        if ($fixture.HasExited) { break }
        Start-Sleep -Milliseconds 500
    }
    $tcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 8124 -InformationLevel Quiet -WarningAction SilentlyContinue
    if (-not $tcp) {
        $outText = if (Test-Path $fixtureOut) { Get-Content $fixtureOut -Raw } else { "" }
        $errText = if (Test-Path $fixtureErr) { Get-Content $fixtureErr -Raw } else { "" }
        if ($outText -or $errText) {
            throw "Isolated backend fixture failed to start.`nSTDOUT: $outText`nSTDERR: $errText"
        }
        throw "Isolated backend fixture did not become reachable on port 8124."
    }
}

function Start-OfficerFixture {
    $suiteRoot = Join-Path $reportRoot "officer"
    New-Item -ItemType Directory -Force -Path $suiteRoot | Out-Null
    $fixtureOut = Join-Path $suiteRoot "fixture.stdout.log"
    $fixtureErr = Join-Path $suiteRoot "fixture.stderr.log"
    $fixtureScript = Join-Path $frontend "e2e\officer-v4\serve_fixture.py"
    $fixture = Start-Process -PassThru -FilePath $venvPython `
        -ArgumentList ('"' + $fixtureScript + '"') `
        -WorkingDirectory $root -WindowStyle Hidden `
        -RedirectStandardOutput $fixtureOut -RedirectStandardError $fixtureErr
    $script:ownedProcessIds += $fixture.Id
    $deadline = (Get-Date).AddSeconds(45)
    while ((Get-Date) -lt $deadline) {
        $tcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 8124 -InformationLevel Quiet -WarningAction SilentlyContinue
        if ($tcp -or $fixture.HasExited) { break }
        Start-Sleep -Milliseconds 500
    }
    $tcp = Test-NetConnection -ComputerName "127.0.0.1" -Port 8124 -InformationLevel Quiet -WarningAction SilentlyContinue
    if (-not $tcp) {
        $outText = if (Test-Path $fixtureOut) { Get-Content $fixtureOut -Raw } else { "" }
        $errText = if (Test-Path $fixtureErr) { Get-Content $fixtureErr -Raw } else { "" }
        throw "Officer fixture failed to start.`nSTDOUT: $outText`nSTDERR: $errText"
    }
    $outText = Get-Content $fixtureOut -Raw
    $match = [regex]::Match($outText, "Browser fixture input:\s*(.+)")
    if (-not $match.Success) {
        throw "Officer fixture started but did not report its browser-input.json path."
    }
    return $match.Groups[1].Value.Trim()
}

function Find-FixtureFile {
    $candidate = Get-ChildItem (Join-Path $root "test-results") -Recurse -Filter browser-input.json |
        Sort-Object LastWriteTime -Descending |
        Select-Object -First 1
    if (-not $candidate) {
        throw "No isolated fixture browser-input.json was found."
    }
    return $candidate.FullName
}

function Stop-Fixture {
    $fixtureProcesses = Get-CimInstance Win32_Process |
        Where-Object { $_.CommandLine -match "serve_fixture\.py" -and $_.ProcessId -in $script:ownedProcessIds }
    foreach ($process in $fixtureProcesses) {
        Stop-Process -Id $process.ProcessId -Force -ErrorAction SilentlyContinue
    }
}

try {
    Set-Location $frontend

    $env:NEXT_PUBLIC_NIVARAN_API_BASE = "http://127.0.0.1:8124"
    $env:NIVARAN_USE_E5 = "0"
    $env:NIVARAN_LLM_PROVIDER = "none"
    $env:HF_HUB_OFFLINE = "1"
    $env:TRANSFORMERS_OFFLINE = "1"
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "Fixture-aligned frontend build failed." }

    $nextCli = Join-Path $frontend "node_modules\next\dist\bin\next"
    $frontendProcess = Start-Process -PassThru -FilePath "node.exe" `
        -ArgumentList ('"' + $nextCli + '"',"start","-H","127.0.0.1","-p","3100") `
        -WorkingDirectory $frontend -WindowStyle Hidden
    $script:ownedProcessIds += $frontendProcess.Id

    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        try {
            Invoke-WebRequest -Uri "http://127.0.0.1:3100/" -UseBasicParsing -TimeoutSec 2 | Out-Null
            break
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }

    $env:E2E_BASE_URL = "http://127.0.0.1:3100"
    $env:E2E_API_URL = "http://127.0.0.1:8124"
    $suiteGroups = @(
        [pscustomobject]@{ Name = "phase1"; Spec = "e2e/phase1-account-geography.spec.ts" },
        [pscustomobject]@{ Name = "citizen-phase2"; Spec = "e2e/citizen-phase2.spec.ts" },
        [pscustomobject]@{ Name = "citizen-preview"; Spec = "e2e/citizen-preview.spec.ts" },
        [pscustomobject]@{ Name = "regional"; Spec = "e2e/regional-admin.spec.ts" },
        [pscustomobject]@{ Name = "auditor"; Spec = "e2e/auditor.spec.ts" },
        [pscustomobject]@{ Name = "accessibility"; Spec = "e2e/accessibility.spec.ts" }
    )

    $playwrightExit = 0
    foreach ($suite in $suiteGroups) {
        $suiteName = [string]$suite.Name
        $script:currentSuite = $suiteName
        Start-Fixture
        $fixtureFile = Find-FixtureFile
        $env:PHASE1_FIXTURE = $fixtureFile
        $suiteArgs = @($suite.Spec)
        npx playwright test @suiteArgs --project chromium --reporter=line
        $groupExit = $LASTEXITCODE
        if ($groupExit -ne 0) {
            $playwrightExit = $groupExit
        }
        $suiteRoot = Join-Path $reportRoot $suiteName
        Copy-Item (Join-Path $frontend "test-results") (Join-Path $suiteRoot "test-results") -Recurse -Force -ErrorAction SilentlyContinue
        $script:runResults += [pscustomobject]@{
            suite = $suiteName
            spec = $suite.Spec
            exit_code = $groupExit
            evidence_path = $suiteRoot
        }
        Stop-Fixture
        Start-Sleep -Seconds 1
    }

    $script:currentSuite = "officer"
    $officerFixture = Start-OfficerFixture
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

    $script:runResults | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $reportRoot "run-summary.json") -Encoding UTF8
    Write-Output "Acceptance evidence: $reportRoot"

    if ($playwrightExit -ne 0) {
        throw "Browser acceptance runner failed with exit code $playwrightExit."
    }
}
finally {
    Stop-OwnedProcesses
    foreach ($name in $environmentNames) {
        $value = $script:initialEnvironment[$name]
        if ($null -eq $value) {
            Remove-Item ("Env:" + $name) -ErrorAction SilentlyContinue
        } else {
            Set-Item ("Env:" + $name) $value
        }
    }

    if ($RestoreStandardRuntime) {
        Set-Location $frontend
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Restoring the standard production frontend build failed." }
    }
}
