[CmdletBinding()]
param(
    [switch]$Owner,
    [switch]$Gemini,
    [ValidatePattern("^v1-0[0-8][0-9]$")][string]$Retry503,
    [switch]$RotatedLangfuse,
    [ValidateRange(0,89)][int]$StartOffset=22,
    [ValidateRange(1,12)][int]$Polls=6,
    [string[]]$Steps,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Missing backend virtual environment.' }
$options = @('--offset',"$StartOffset",'--polls',"$Polls")
if (-not $PSBoundParameters.ContainsKey('StartOffset')) { $options += '--fill' }
if ($Retry503) {
    $Steps = @('gemini')
    $Gemini = $true
    $options += @('--retry-503',$Retry503)
}
if ($Steps) { $options += @('--steps',($Steps -join ',')) }
if ($Force) { $options += '--force' }
$names = @('NIVARAN_ACCEPTANCE_PSHOME','LANGFUSE_PUBLIC_KEY','LANGFUSE_SECRET_KEY','LANGFUSE_BASE_URL','LANGFUSE_TRACE_PUBLIC','NIVARAN_TRIAL_GEMINI_KEY')
$before = @{}
try {
    foreach ($name in $names) {
        $before[$name] = [Environment]::GetEnvironmentVariable($name,'Process')
        [Environment]::SetEnvironmentVariable($name,$null,'Process')
    }
    $env:NIVARAN_ACCEPTANCE_PSHOME = $PSHOME
    if ($RotatedLangfuse -or ($Owner -and (Read-Host 'Revoked old key and created a new project pair? [y/N]') -eq 'y')) {
        $url = Read-Host 'Langfuse project origin (https://cloud.langfuse.com or https://us.cloud.langfuse.com)'
        if ($url -in @('https://cloud.langfuse.com','https://us.cloud.langfuse.com')) {
            try {
                & "$PSScriptRoot/Initialize-PrivateLangfuse.ps1" -ProjectBaseUrl $url
                $options += '--rotated'
            } catch { Write-Warning 'Skipped incomplete Langfuse setup.' }
        } else { Write-Warning 'Skipping unrecognized Langfuse origin.' }
    }
    if ($Gemini -or ($Owner -and (Read-Host 'Use available free quota on the frozen Gemini fixtures? [y/N]') -eq 'y')) {
        try {
            & "$PSScriptRoot/Initialize-ModelTrial.ps1" -Provider gemini
            $options += '--gemini'
        } catch { Write-Warning 'Skipped incomplete Gemini setup.' }
    }
    & $python "$PSScriptRoot/complete_backend.py" @options
    $code = $LASTEXITCODE
} finally {
    foreach ($name in $before.Keys) {
        [Environment]::SetEnvironmentVariable($name,$before[$name],'Process')
    }
    $before.Clear()
}
exit $code
