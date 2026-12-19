[CmdletBinding()]
param([Parameter(Mandatory)][ValidateSet('gemini','groq')][string]$Provider)
$ErrorActionPreference = 'Stop'
$key = Read-Host "Enter the $Provider key for an unbilled test project" -AsSecureString
try {
    if ($key.Length -eq 0) { throw "Empty trial key" }
    $name = 'NIVARAN_TRIAL_' + $Provider.ToUpperInvariant() + '_KEY'
    [Environment]::SetEnvironmentVariable($name, [Net.NetworkCredential]::new('', $key).Password, 'Process')
} finally {
    $key.Dispose()
}
