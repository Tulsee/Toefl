# One-time setup: installs dependencies, builds the web app, checks content and renders audio.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Step($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Fail($text) { Write-Host "`n$text" -ForegroundColor Red; exit 1 }

Step 'Checking tools'
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Fail "uv (the Python manager) is not installed.`nInstall it with:  winget install --id=astral-sh.uv -e`nthen open a new terminal and run setup.bat again."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Fail "Node.js is not installed.`nInstall the LTS version from https://nodejs.org (or: winget install OpenJS.NodeJS.LTS)`nthen open a new terminal and run setup.bat again."
}
Write-Host "uv $(uv --version)  |  node $(node --version)"

Step 'Installing the local service (Python)'
# The asr extra adds local speech transcription (Faster Whisper). A plain "uv sync" would remove it again.
uv sync --project services/local_api --extra asr
if ($LASTEXITCODE) {
    Write-Host 'Speech transcription could not be installed; continuing without it.' -ForegroundColor Yellow
    uv sync --project services/local_api
    if ($LASTEXITCODE) { Fail 'Python dependencies could not be installed.' }
}

Step 'Installing and building the web app'
Push-Location apps/web
if (Test-Path package-lock.json) { npm ci --no-audit --no-fund } else { npm install --no-audit --no-fund }
if ($LASTEXITCODE) { Pop-Location; Fail 'Web dependencies could not be installed.' }
npm run build
if ($LASTEXITCODE) { Pop-Location; Fail 'The web app could not be built.' }
Pop-Location

Step 'Checking content'
uv run --project services/local_api python scripts/validate_content.py
if ($LASTEXITCODE) { Fail 'Content has errors (see above).' }

Step 'Rendering audio with the built-in Windows voices'
uv run --project services/local_api python scripts/generate_audio.py
if ($LASTEXITCODE) { Write-Host 'Audio rendering failed; the app will use the browser voice instead.' -ForegroundColor Yellow }

if (-not (Get-ChildItem -Directory -Path 'models' -Filter 'faster-whisper-*' -ErrorAction SilentlyContinue)) {
    Write-Host "`nOptional: to transcribe Speaking recordings, download a speech model once (about 150 MB):" -ForegroundColor Yellow
    Write-Host '  uv run --project services/local_api python scripts/get_speech_model.py'
}

Write-Host "`nSetup complete. Run start.bat to open Bandwise." -ForegroundColor Green
