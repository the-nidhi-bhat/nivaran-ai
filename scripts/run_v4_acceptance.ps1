param(
    [switch]$RestoreStandardRuntime
)

$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$frontend = Join-Path $root "frontend"
$venvPython = Join-Path $root ".venv-v4\Scripts\python.exe"
$reportRoot = Join-Path $root "reports\acceptance-run"
$script:ownedProcessIds = @()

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
    $fixtureOut = Join-Path $reportRoot "fixture.stdout.log"
    $fixtureErr = Join-Path $reportRoot "fixture.stderr.log"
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
        ,@("phase1", "e2e/phase1-account-geography.spec.ts"),
        ,@("citizen-phase2", "e2e/citizen-phase2.spec.ts"),
        ,@("citizen-preview", "e2e/citizen-preview.spec.ts"),
        ,@("regional", "e2e/regional-admin.spec.ts"),
        ,@("auditor", "e2e/auditor.spec.ts")
    )

    $playwrightExit = 0
    foreach ($suite in $suiteGroups) {
        Start-Fixture
        $fixtureFile = Find-FixtureFile
        $env:PHASE1_FIXTURE = $fixtureFile
        $suiteName = $suite[0]
        $suiteArgs = @($suite[1..($suite.Count - 1)])
        npx playwright test @suiteArgs --project chromium --reporter=line
        $groupExit = $LASTEXITCODE
        if ($groupExit -ne 0) {
            $playwrightExit = $groupExit
        }
        Stop-Fixture
        Start-Sleep -Seconds 1
    }

    Copy-Item (Join-Path $frontend "playwright-report") (Join-Path $reportRoot "playwright-report") -Recurse -Force -ErrorAction SilentlyContinue
    Copy-Item (Join-Path $frontend "test-results") (Join-Path $reportRoot "test-results") -Recurse -Force -ErrorAction SilentlyContinue

    if ($playwrightExit -ne 0) {
        throw "Browser acceptance runner failed with exit code $playwrightExit."
    }
}
finally {
    Stop-OwnedProcesses
    Remove-Item Env:NEXT_PUBLIC_NIVARAN_API_BASE -ErrorAction SilentlyContinue
    Remove-Item Env:E2E_BASE_URL -ErrorAction SilentlyContinue
    Remove-Item Env:E2E_API_URL -ErrorAction SilentlyContinue
    Remove-Item Env:PHASE1_FIXTURE -ErrorAction SilentlyContinue

    if ($RestoreStandardRuntime) {
        Set-Location $frontend
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Restoring the standard production frontend build failed." }
    }
}
