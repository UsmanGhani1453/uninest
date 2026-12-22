# Adds or removes the sample listings on the live site. Started by "Sample listings.cmd".
# Uses the connection string that "Back up UniNest" saved, encrypted, for this Windows account.

$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$python = Join-Path $backend 'venv\Scripts\python.exe'
$savedFile = Join-Path $env:LOCALAPPDATA 'UniNest\live-database.txt'

try {
    if (-not (Test-Path $savedFile)) { throw 'Run "Back up UniNest" first. It remembers how to reach the live database.' }
    try {
        $secure = Get-Content $savedFile | ConvertTo-SecureString
    } catch {
        throw 'The saved connection string cannot be read. Run "Back up UniNest" again.'
    }

    Write-Host 'Sample listings on the LIVE site'
    Write-Host '  1  Add the 5 marked samples'
    Write-Host '  2  Remove all samples'
    $choice = Read-Host 'Type 1 or 2, then press Enter'
    $action = switch ($choice.Trim()) { '1' { 'add' } '2' { 'remove' } default { throw 'Nothing was changed.' } }

    $env:MONGODB_URL = (New-Object System.Net.NetworkCredential('', $secure)).Password
    $env:DATABASE_NAME = 'uninest'
    Push-Location $backend
    try {
        & $python -m scripts.sample_listings $action
        $worked = $LASTEXITCODE -eq 0
    } finally {
        Pop-Location
        Remove-Item Env:MONGODB_URL, Env:DATABASE_NAME
    }
    if (-not $worked) { throw 'It did not work. Check your internet connection and try again.' }
    Write-Host 'Done.' -ForegroundColor Green
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
