param(
    [switch]$ShowPasswords
)

$credentialPath = Join-Path $PSScriptRoot "..\\.acceptance-private\\nivaran-demo-credentials.protected"
$bootstrapPath = Join-Path $PSScriptRoot "..\\.acceptance-private\\nivaran-bootstrap-token.protected"

if (-not (Test-Path $credentialPath) -or -not (Test-Path $bootstrapPath)) {
    throw "The operator credential vault has not been provisioned."
}

Add-Type -AssemblyName System.Security
$credentials = [System.Text.Encoding]::UTF8.GetString(
    [Security.Cryptography.ProtectedData]::Unprotect(
        [System.IO.File]::ReadAllBytes((Resolve-Path $credentialPath)),
        $null,
        [Security.Cryptography.DataProtectionScope]::CurrentUser
    )
) | ConvertFrom-Json

$accounts = [ordered]@{
    citizen = [ordered]@{username="demo-citizen"; password=([string]$credentials.citizen)}
    officer = [ordered]@{username="demo-officer"; password=([string]$credentials.officer)}
    regional_admin = [ordered]@{username="demo-regional-admin"; password=([string]$credentials.regional_admin)}
    auditor = [ordered]@{username="demo-auditor"; password=([string]$credentials.auditor)}
}

if ($ShowPasswords) {
    $accounts | ConvertTo-Json -Depth 4
} else {
    $accounts.Keys | ForEach-Object {
        [PSCustomObject]@{
            Role = $_
            Username = $accounts[$_].username
            Password = "Use -ShowPasswords to reveal locally"
        }
    } | Format-Table -AutoSize
}
