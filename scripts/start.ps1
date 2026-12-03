# Starts the local service and opens Bandwise in the default browser. Press Ctrl+C to stop.
param([int]$Port = 8765, [switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Url = "http://127.0.0.1:$Port"

function Test-Running {
    try { return (Invoke-RestMethod "$Url/api/health" -TimeoutSec 2).ok -eq $true } catch { return $false }
}

if (Test-Running) {
    Write-Host "Bandwise is already running at $Url"
    if (-not $NoBrowser) { Start-Process $Url }
    exit 0
}
if (-not (Test-Path 'apps/web/dist/index.html')) {
    Write-Host 'The web app has not been built yet. Running setup first...' -ForegroundColor Yellow
    & (Join-Path $PSScriptRoot 'setup.ps1')
    if ($LASTEXITCODE) { exit 1 }
}

if (-not $NoBrowser) {
    # Open the browser as soon as the service answers.
    Start-Job -ArgumentList $Url -ScriptBlock {
        param($u)
        for ($i = 0; $i -lt 60; $i++) {
            try { if ((Invoke-RestMethod "$u/api/health" -TimeoutSec 1).ok) { Start-Process $u; return } } catch {}
            Start-Sleep -Milliseconds 500
        }
    } | Out-Null
}

if (-not $env:BANDWISE_WHISPER_MODEL_DIR) {
    # Use a downloaded speech model automatically (see scripts/get_speech_model.py).
    $speech = Get-ChildItem -Directory -Path (Join-Path $Root 'models') -Filter 'faster-whisper-*' -ErrorAction SilentlyContinue |
        Select-Object -First 1
    if ($speech) { $env:BANDWISE_WHISPER_MODEL_DIR = $speech.FullName; Write-Host "Speech transcription: $($speech.Name)" }
}

Write-Host "Starting Bandwise at $Url  (press Ctrl+C to stop)" -ForegroundColor Green
uv run --project services/local_api uvicorn app.main:app --app-dir services/local_api --host 127.0.0.1 --port $Port --log-level warning
