# Saves the keys of a Safepay TEST account for the practice site. Started by "Save Safepay keys.cmd".
# They are encrypted for this Windows account and kept outside the project, so they can't reach GitHub.
param([Security.SecureString]$PublicKey, [Security.SecureString]$SecretKey)

$ErrorActionPreference = 'Stop'
$folder = Join-Path $env:LOCALAPPDATA 'UniNest'
$savedFile = Join-Path $folder 'safepay-test.json'

function Get-Plain([Security.SecureString]$value) {
    (New-Object System.Net.NetworkCredential('', $value)).Password.Trim()
}

try {
    Write-Host 'Keys of your Safepay TEST account. What you paste is not shown.'
    if (-not $PublicKey) { $PublicKey = Read-Host 'Paste the Public key, then press Enter' -AsSecureString }
    if (-not (Get-Plain $PublicKey).StartsWith('sec_')) { throw 'That is not the Public key: it starts with sec_. Nothing was saved.' }
    if (-not $SecretKey) { $SecretKey = Read-Host 'Paste the Secret key, then press Enter' -AsSecureString }
    $secret = Get-Plain $SecretKey
    if ($secret -notmatch '^[\x21-\x7E]{32,}$' -or $secret.StartsWith('sec_')) { throw 'That is not the Secret key: it is the longer one, below the Public key. Nothing was saved.' }

    Write-Host 'Checking with Safepay...'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    try {
        # Only the test server is ever asked, so a key for real payments is refused here.
        $null = Invoke-RestMethod -Method Post -Uri 'https://sandbox.api.getsafepay.com/client/passport/v1/token' `
            -Headers @{ 'X-SFPY-MERCHANT-SECRET' = $secret } -ContentType 'application/json' -Body '{}' -TimeoutSec 20
    } catch {
        $response = $_.Exception.Response
        if ($response -and [int]$response.StatusCode -in 401, 403) { throw 'Safepay did not accept the Secret key. Copy it again. Nothing was saved.' }
        throw 'Safepay could not be reached or gave an unexpected answer. Nothing was saved.'
    }

    $null = New-Item -ItemType Directory -Force $folder
    @{
        public = ConvertTo-SecureString (Get-Plain $PublicKey) -AsPlainText -Force | ConvertFrom-SecureString
        secret = ConvertTo-SecureString $secret -AsPlainText -Force | ConvertFrom-SecureString
    } | ConvertTo-Json | Set-Content $savedFile -Encoding ASCII
    Write-Host 'Done. Safepay accepted the key, and both are saved on this computer.' -ForegroundColor Green
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
