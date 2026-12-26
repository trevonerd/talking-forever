param([string]$Client = 'E:\World of Warcraft\_forever_', [switch]$Test)
$ErrorActionPreference = 'Stop'
$Client = (Resolve-Path -LiteralPath $Client).Path
$flavor = Join-Path $Client '.flavor.info'
if (!(Test-Path -LiteralPath $flavor) -or (Get-Content -LiteralPath $flavor) -notcontains 'wowf') {
    throw 'Choose the installed _forever_ client directory.'
}
$exe = Get-Item -LiteralPath (Join-Path $Client 'Wow.exe')
if ($exe.VersionInfo.FileVersion -notlike '1.60.1.*') { throw 'This package targets Forever 1.60.1.' }
$addonName = if ($Test) { 'TalkingForeverTest' } else { 'TalkingForever' }
$path = $Client
foreach ($part in @('Interface','AddOns',$addonName)) {
    $path = Join-Path $path $part
    if (!(Test-Path -LiteralPath $path)) {
        if ($part -ne $addonName) { throw "Missing $path" }
        [void][IO.Directory]::CreateDirectory($path)
    }
    $entry=Get-Item -LiteralPath $path -Force
    if (!$entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected an ordinary directory at $path"
    }
}
$names = @('TalkingForever.toc','Locale.lua','Draft.lua','VoiceDraft.lua','PadDestination.lua','Interface.lua','Bindings.xml','Microphone.tga','MicrophoneGlyph.tga','LICENSE')
function Get-InstalledName($name) {
    if ($name -eq 'TalkingForever.toc') { return "$addonName.toc" }
    return $name
}
foreach ($name in $names) {
    $src=Join-Path (Join-Path $PSScriptRoot 'TalkingForever') $name
    $dest=Join-Path $path (Get-InstalledName $name)
    if (!(Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing source $name" }
    if (Test-Path -LiteralPath $dest) {
        $entry=Get-Item -LiteralPath $dest -Force
        if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected file type: $dest" }
    }
}
$testGuard = @'
if C_AddOns.IsAddOnLoaded("TalkingForever") then
    local reminder=CreateFrame("Frame")
    reminder:RegisterEvent("PLAYER_LOGIN")
    reminder:SetScript("OnEvent",function()
        local message = GetLocale()=="itIT" and
            "Talking Forever Test: disattiva l'addon di CurseForge per provare le azioni Gamepad." or
            "Talking Forever Test: disable the CurseForge addon to try the Gamepad actions."
        DEFAULT_CHAT_FRAME:AddMessage(message)
    end)
    return
end
'@
foreach ($name in $names) {
    $src=Join-Path (Join-Path $PSScriptRoot 'TalkingForever') $name
    $dest=Join-Path $path (Get-InstalledName $name)
    $tmp=Join-Path $path ([guid]::NewGuid().ToString()+'.tmp')
    try {
        if ($Test -and $name -match '\.(lua|xml|toc)$') {
            $content=[IO.File]::ReadAllText($src).Replace('TalkingForever','TalkingForeverTest').Replace('TALKINGFOREVER','TALKINGFOREVERTEST')
            $content=$content.Replace('Talking Forever','Talking Forever Test')
            $content=$content.Replace('TF Push-to-Talk','TFT Push-to-Talk').Replace('TF Continuous','TFT Continuous')
            $content=$content.Replace('name="TF P"','name="TFT P"').Replace('name="TF C"','name="TFT C"')
            $content=$content.Replace('"/tf"','"/tft"').Replace('"/talkingforever"','"/talkingforevertest"')
            $newline=[Environment]::NewLine
            if ($name -eq 'TalkingForever.toc') {
                $content='## DefaultState: disabled'+$newline+$content
            } elseif ($name -eq 'Interface.lua') {
                $content=$testGuard+$newline+$content
            }
            [IO.File]::WriteAllText($tmp,$content,[Text.UTF8Encoding]::new($false))
            $hash=(Get-FileHash -LiteralPath $tmp).Hash
        } else {
            [IO.File]::Copy($src,$tmp)
            $hash=(Get-FileHash -LiteralPath $src).Hash
            if ((Get-FileHash -LiteralPath $tmp).Hash -ne $hash) { throw "Verification failed: $name" }
        }
        if ([IO.File]::Exists($dest)) { [IO.File]::Replace($tmp,$dest,[NullString]::Value) }
        else { [IO.File]::Move($tmp,$dest) }
    } finally { if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } }
    if ((Get-FileHash -LiteralPath $dest).Hash -ne $hash) { throw "Installed hash mismatch: $name" }
}
"Verified $($names.Count) files in $path"
