# Runs a practice copy of UniNest on this computer. Started by "Practise UniNest.cmd".
# It has its own database, so neither the live site nor your usual local data is touched.

$ErrorActionPreference = 'Stop'
$backend = Split-Path -Parent $PSScriptRoot
$python = Join-Path $backend 'venv\Scripts\python.exe'
$api = $null
try {
    Push-Location $backend
    & $python -m scripts.practice
    if ($LASTEXITCODE -ne 0) { throw 'The practice copy did not start.' }

    $env:DATABASE_NAME = 'uninest_practice'
    $env:FRONTEND_ORIGINS = 'http://localhost:5199'
    $keysFile = Join-Path $env:LOCALAPPDATA 'UniNest\safepay-test.json'
    if (Test-Path $keysFile) {
        try {
            $keys = Get-Content $keysFile -Raw | ConvertFrom-Json
            $env:SAFEPAY_PUBLIC_KEY = (New-Object System.Net.NetworkCredential('', ($keys.public | ConvertTo-SecureString))).Password
            $env:SAFEPAY_SECRET_KEY = (New-Object System.Net.NetworkCredential('', ($keys.secret | ConvertTo-SecureString))).Password
            Write-Host 'Online deposits are on, with pretend money.'
        } catch {
            throw 'The saved Safepay keys cannot be read. Run "Save Safepay keys" again.'
        }
    } else {
        Write-Host 'Online deposits are off. "Save Safepay keys" turns them on.'
    }
    $api = Start-Process $python -ArgumentList '-m uvicorn app.main:app --port 8001 --log-level warning' -WorkingDirectory $backend -NoNewWindow -PassThru
    Write-Host 'Practice site: http://localhost:5199' -ForegroundColor Green
    Write-Host 'To stop it, press Ctrl+C or close this window.'
    # Only the API needs the keys.
    Remove-Item Env:SAFEPAY_PUBLIC_KEY, Env:SAFEPAY_SECRET_KEY -ErrorAction SilentlyContinue
    $env:VITE_API_BASE_URL = 'http://localhost:8001/api/v1'
    Set-Location (Join-Path (Split-Path -Parent $backend) 'frontend')
    & node 'node_modules\vite\bin\vite.js' --port 5199 --strictPort
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
} finally {
    if ($api -and -not $api.HasExited) { Stop-Process -Id $api.Id -Force }
    Remove-Item Env:DATABASE_NAME, Env:FRONTEND_ORIGINS, Env:SAFEPAY_PUBLIC_KEY, Env:SAFEPAY_SECRET_KEY, Env:VITE_API_BASE_URL -ErrorAction SilentlyContinue
    Pop-Location
}
