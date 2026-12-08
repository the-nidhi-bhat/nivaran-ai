# Run in the same private PowerShell session used to start the backend.
[CmdletBinding()]
param([Parameter(Mandatory)][uri]$ProjectBaseUrl)

if ($ProjectBaseUrl.Scheme -ne 'https' -or -not $ProjectBaseUrl.Host -or
    $ProjectBaseUrl.UserInfo -or $ProjectBaseUrl.Query -or $ProjectBaseUrl.Fragment) {
    throw 'Supply the HTTPS base URL for the Langfuse project host.'
}
$publicKey = Read-Host 'Langfuse project public key' -AsSecureString
$secretKey = Read-Host 'Langfuse project secret key' -AsSecureString
try {
    if ($publicKey.Length -eq 0 -or $secretKey.Length -eq 0) {
        throw 'Both project keys are required.'
    }
    $env:LANGFUSE_BASE_URL = $ProjectBaseUrl.AbsoluteUri.TrimEnd('/')
    $env:LANGFUSE_PUBLIC_KEY = [System.Net.NetworkCredential]::new('', $publicKey).Password
    $env:LANGFUSE_SECRET_KEY = [System.Net.NetworkCredential]::new('', $secretKey).Password
    $env:LANGFUSE_TRACE_PUBLIC = '0'
    Write-Output 'Private Langfuse configuration is ready for child processes of this session.'
} finally {
    $publicKey.Dispose()
    $secretKey.Dispose()
}
