# Stops the Bandwise service started by start.bat or start-lan.bat.
param([ValidateRange(1, 65535)][int]$Port = 8765)
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$ProjectPython = Join-Path $Root 'services\local_api\.venv\Scripts\python.exe'

$ListenerPattern = "^\s*TCP\s+(?:127\.0\.0\.1|0\.0\.0\.0):${Port}\s+\S+\s+LISTENING\s+(\d+)\s*$"
$ListenerIds = @(netstat -ano -p TCP | ForEach-Object {
    if ($_ -match $ListenerPattern) { [int]$Matches[1] }
} | Sort-Object -Unique)

if ($ListenerIds.Count -eq 0) {
    Write-Host "Bandwise is already stopped on port $Port."
    exit 0
}
if ($ListenerIds.Count -ne 1) {
    throw "More than one process is listening on port $Port."
}

$Listener = Get-CimInstance Win32_Process -Filter "ProcessId=$($ListenerIds[0])"
if ($Listener.CommandLine -notmatch '(?:^|\s)-m\s+uvicorn\s+app\.main:app(?:\s|$)' -or
    $Listener.CommandLine -match '(?:^|\s)--reload(?:\s|$)') {
    throw "The listener on port $Port was not started by the Bandwise desktop or LAN launcher."
}

# A Windows virtual environment may start a second Python process from the base install.
if ($Listener.ExecutablePath -ne $ProjectPython) {
    $Launcher = Get-CimInstance Win32_Process -Filter "ProcessId=$($Listener.ParentProcessId)"
    if ($Launcher.ExecutablePath -ne $ProjectPython -or $Launcher.CreationDate -gt $Listener.CreationDate) {
        throw "The listener on port $Port belongs to another Bandwise installation."
    }
}

$Service = Get-Process -Id $Listener.ProcessId
if ([math]::Abs(($Service.StartTime - $Listener.CreationDate).TotalSeconds) -gt 1) {
    throw "The listener on port $Port changed while checking it."
}
& taskkill.exe /PID $Service.Id /F
if ($LASTEXITCODE -ne 0) { throw "Windows could not stop Bandwise on port $Port." }
Wait-Process -Id $Service.Id -Timeout 5 -ErrorAction SilentlyContinue
if (Get-Process -Id $Service.Id -ErrorAction SilentlyContinue) {
    throw "Bandwise did not stop on port $Port."
}
Write-Host "Bandwise stopped on port $Port."
