param([string]$Client = 'E:\World of Warcraft\_forever_')
$ErrorActionPreference = 'Stop'
$Client = (Resolve-Path -LiteralPath $Client).Path
$flavor = Join-Path $Client '.flavor.info'
if (!(Test-Path -LiteralPath $flavor) -or (Get-Content -LiteralPath $flavor) -notcontains 'wowf') {
    throw 'Choose the installed _forever_ client directory.'
}
$exe = Get-Item -LiteralPath (Join-Path $Client 'Wow.exe')
if ($exe.VersionInfo.FileVersion -notlike '1.60.1.*') { throw 'This package targets Forever 1.60.1.' }
$path = $Client
foreach ($part in @('Interface','AddOns','TalkingForever')) {
    $path = Join-Path $path $part
    if (!(Test-Path -LiteralPath $path)) {
        if ($part -ne 'TalkingForever') { throw "Missing $path" }
        [void][IO.Directory]::CreateDirectory($path)
    }
    $entry=Get-Item -LiteralPath $path -Force
    if (!$entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Expected an ordinary directory at $path"
    }
}
$names = @('TalkingForever.toc','Locale.lua','Draft.lua','VoiceDraft.lua','Interface.lua','Bindings.xml','Microphone.tga','MicrophoneGlyph.tga','LICENSE')
foreach ($name in $names) {
    $src=Join-Path (Join-Path $PSScriptRoot 'TalkingForever') $name
    $dest=Join-Path $path $name
    if (!(Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing source $name" }
    if (Test-Path -LiteralPath $dest) {
        $entry=Get-Item -LiteralPath $dest -Force
        if ($entry.PSIsContainer -or ($entry.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected file type: $dest" }
    }
}
foreach ($name in $names) {
    $src=Join-Path (Join-Path $PSScriptRoot 'TalkingForever') $name
    $dest=Join-Path $path $name
    $tmp=Join-Path $path ([guid]::NewGuid().ToString()+'.tmp')
    try {
        [IO.File]::Copy($src,$tmp)
        if ((Get-FileHash -LiteralPath $tmp).Hash -ne (Get-FileHash -LiteralPath $src).Hash) { throw "Verification failed: $name" }
        if ([IO.File]::Exists($dest)) { [IO.File]::Replace($tmp,$dest,[NullString]::Value) }
        else { [IO.File]::Move($tmp,$dest) }
    } finally { if ([IO.File]::Exists($tmp)) { [IO.File]::Delete($tmp) } }
    if ((Get-FileHash -LiteralPath $src).Hash -ne (Get-FileHash -LiteralPath $dest).Hash) { throw "Installed hash mismatch: $name" }
}
"Verified $($names.Count) files in $path"
