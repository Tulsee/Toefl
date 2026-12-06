# Starts the local service and opens Bandwise in the default browser. Press Ctrl+C to stop.
param([int]$Port = 8765, [switch]$NoBrowser, [switch]$Lan, [string]$LanAddress)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Url = "http://127.0.0.1:$Port"
$BindAddress = '127.0.0.1'
$PhoneUrl = $null

if ($Lan -or $LanAddress) {
    $Candidates = foreach ($Adapter in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($Adapter.OperationalStatus -ne 'Up' -or $Adapter.NetworkInterfaceType -eq 'Loopback') { continue }
        $Properties = $Adapter.GetIPProperties()
        $HasGateway = $Properties.GatewayAddresses | Where-Object { $_.Address.AddressFamily -eq 'InterNetwork' }
        foreach ($Address in $Properties.UnicastAddresses) {
            $IP = $Address.Address.IPAddressToString
            if ($Address.Address.AddressFamily -ne 'InterNetwork' -or $IP -like '169.254.*') { continue }
            if ($LanAddress -and $IP -ne $LanAddress) { continue }
            if (-not $LanAddress -and (-not $HasGateway -or $Adapter.NetworkInterfaceType -notin 'Wireless80211', 'Ethernet')) { continue }
            [pscustomobject]@{ IP = $IP; Prefix = $Address.PrefixLength; WiFi = $Adapter.NetworkInterfaceType -eq 'Wireless80211' }
        }
    }
    $Selected = $Candidates | Sort-Object WiFi -Descending | Select-Object -First 1
    if (-not $Selected) {
        Write-Error 'No matching IPv4 network adapter. Connect to Wi-Fi or specify the laptop IPv4 address with -LanAddress.'
    }
    $env:BANDWISE_LAN_ADDRESS = "$($Selected.IP)/$($Selected.Prefix)"
    $BindAddress = '0.0.0.0'
    $PhoneUrl = "http://$($Selected.IP):$Port"
} else {
    Remove-Item Env:BANDWISE_LAN_ADDRESS -ErrorAction SilentlyContinue
}

function Test-Running {
    param([string]$Address)
    try { return (Invoke-RestMethod "$Address/api/health" -TimeoutSec 2).ok -eq $true } catch { return $false }
}

if (Test-Running $Url) {
    if ($PhoneUrl -and -not (Test-Running $PhoneUrl)) {
        Write-Error 'Bandwise is running on this laptop only. Close the running Bandwise window and start LAN mode again.'
    }
    Write-Host "Bandwise is already running at $Url"
    if ($PhoneUrl) { Write-Host "Open on your phone: $PhoneUrl" -ForegroundColor Cyan }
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
if ($PhoneUrl) { Write-Host "Open on your phone on the same Wi-Fi: $PhoneUrl" -ForegroundColor Cyan }
$ServerArgs = @('-m', 'uvicorn', 'app.main:app', '--app-dir', 'services/local_api',
                '--host', $BindAddress, '--port', $Port, '--no-proxy-headers', '--log-level', 'warning')
$Python = Join-Path $Root 'services/local_api/.venv/Scripts/python.exe'
if (Test-Path $Python) {
    & $Python @ServerArgs
} else {
    uv run --project services/local_api python @ServerArgs
}
exit $LASTEXITCODE
