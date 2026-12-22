# Saves a copy of the live database to backend\backups. Started by "Back up UniNest.cmd".
# The first time, it asks for the Atlas connection string and remembers it, encrypted by Windows so
# that only this Windows account on this computer can read it.

$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$python = Join-Path $backend 'venv\Scripts\python.exe'
$savedFile = Join-Path $env:LOCALAPPDATA 'UniNest\live-database.txt'

function Read-Hidden([string]$prompt) {
    $secure = Read-Host $prompt -AsSecureString
    (New-Object System.Net.NetworkCredential('', $secure)).Password.Trim()
}

function Read-Address {
    Write-Host 'In Atlas, open your live cluster, choose Connect, then Drivers, and copy the connection string.'
    Write-Host 'What you paste here stays hidden.'
    $address = Read-Hidden 'Connection string'
    if ($address -notmatch '^mongodb(\+srv)?://') {
        throw 'That is not a connection string. It should start with mongodb+srv://'
    }
    # Atlas leaves a gap for the password in the string it gives.
    if ($address -match '<[^>]*password>') {
        $password = Read-Hidden 'Database password'
        if (-not $password) { throw 'No password was entered.' }
        $address = $address.Replace($Matches[0], [uri]::EscapeDataString($password))
    }
    $address
}

function Save-Address([string]$address) {
    New-Item -ItemType Directory -Force (Split-Path -Parent $savedFile) | Out-Null
    ConvertTo-SecureString $address -AsPlainText -Force | ConvertFrom-SecureString | Set-Content $savedFile -Encoding ASCII
}

function Get-SavedAddress {
    if (-not (Test-Path $savedFile)) { return $null }
    try {
        $secure = Get-Content $savedFile | ConvertTo-SecureString
        (New-Object System.Net.NetworkCredential('', $secure)).Password
    } catch {
        $null  # saved by another Windows account, or damaged
    }
}

try {
    if (-not (Test-Path $python)) { throw 'The backend is not set up on this computer. See backend\README.md.' }
    $address = Get-SavedAddress
    $isNew = -not $address
    if ($isNew) { $address = Read-Address }

    Write-Host 'Saving a copy of the live database. This can take a minute...'
    $env:MONGODB_URL = $address
    $env:DATABASE_NAME = 'uninest'
    Push-Location $backend
    try {
        & $python -m scripts.backup save
        $worked = $LASTEXITCODE -eq 0
    } finally {
        Pop-Location
        Remove-Item Env:MONGODB_URL, Env:DATABASE_NAME
    }

    if ($worked) {
        if ($isNew) { Save-Address $address }
        Write-Host ''
        Write-Host 'Done. The file holds names, emails and phone numbers, so keep it private.' -ForegroundColor Green
    } else {
        Write-Host ''
        Write-Host 'No backup was made.' -ForegroundColor Red
        if (-not $isNew -and (Read-Host 'Forget the saved connection string, so you can enter it again? (y/n)') -eq 'y') {
            Remove-Item $savedFile
            Write-Host 'Forgotten. Start the backup again to enter it.'
        }
        exit 1
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
