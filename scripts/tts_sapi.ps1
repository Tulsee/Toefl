# Renders speech clips with the Windows built-in (offline) voices.
# Input: a UTF-8 JSON array of {out, voice, rate, text}. Output: 22.05 kHz 16-bit mono WAV files.
param([Parameter(Mandatory = $true)][string]$JobFile)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech

$jobs = Get-Content -Raw -Encoding UTF8 -LiteralPath $JobFile | ConvertFrom-Json
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$count = 0
foreach ($job in $jobs) {
    $synth.SelectVoice([string]$job.voice)
    $synth.Rate = [int]$job.rate
    $synth.SetOutputToWaveFile([string]$job.out, $format)
    $synth.Speak([string]$job.text)
    $synth.SetOutputToNull()
    $count++
}
$synth.Dispose()
Write-Output "Synthesized $count clip(s)."
