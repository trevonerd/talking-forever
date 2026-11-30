param([Parameter(Mandatory)][string]$Folder)
# Run in Windows PowerShell with English and Italian desktop voices installed.
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$dir = [IO.Directory]::CreateDirectory($Folder)
$format = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(
    16000, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
    [System.Speech.AudioFormat.AudioChannel]::Mono)
foreach ($item in @(
    @('en-US', 'en-US', 'The party is ready. Meet me at the dungeon entrance.'),
    @('it-IT', 'it-IT', 'Il gruppo è pronto. Ci vediamo davanti alla porta del castello.'),
    @('en-US', 'glossary-en', 'Orgrimmar'),
    @('it-IT', 'glossary-it', 'Ci vediamo a Orgrimmar davanti alla banca.'),
    @('en-US', 'tauren-en', 'The Tauren shaman is ready.'),
    @('it-IT', 'tauren-it', 'Il druido Tauren ci aspetta.'),
    @('it-IT', 'tauren-it-short', 'Tauren')
)) {
    $synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
    try {
        $voice = $synth.GetInstalledVoices() | ForEach-Object VoiceInfo |
            Where-Object { $_.Culture.Name -eq $item[0] -and $_.Name -like 'Microsoft*' } | Select-Object -First 1
        if (!$voice) { throw "Missing desktop voice $($item[0])" }
        $synth.SelectVoice($voice.Name)
        $synth.SetOutputToWaveFile((Join-Path $dir.FullName ($item[1]+'.wav')), $format)
        $synth.Speak($item[2])
    } finally { $synth.Dispose() }
}
