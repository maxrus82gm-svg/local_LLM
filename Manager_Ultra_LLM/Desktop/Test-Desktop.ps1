# Windows QA of exact generated ZIP, then a separate fixture with the same UI sources.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$BuildDirectory,
    [Parameter(Mandatory=$true)][string]$EvidenceDirectory,
    [ValidateSet('x64','arm64')][string]$Architecture='x64'
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$build = (Resolve-Path -LiteralPath $BuildDirectory).Path
$out = [IO.Path]::GetFullPath($EvidenceDirectory)
if (Test-Path -LiteralPath $out) { throw 'Evidence directory must be new.' }
New-Item -ItemType Directory -Path $out | Out-Null
$checks = [Collections.Generic.List[object]]::new()
function Add-Check([string]$Id,[string]$Status,[string]$Detail) {
    $checks.Add(@{id=$Id;status=$Status;detail=$Detail})
}
function Start-Checked([string]$Exe,[string]$Working,[bool]$WaitForWindow) {
    $p = Start-Process -FilePath $Exe -WorkingDirectory $Working -PassThru
    try {
        if ($WaitForWindow) {
            $deadline = [DateTime]::UtcNow.AddSeconds(35)
            do {
                Start-Sleep -Milliseconds 250
                $p.Refresh()
                if ($p.HasExited) { throw "Packaged app exited early: $($p.ExitCode)" }
            } until (($p.MainWindowHandle -ne 0 -and $p.MainWindowTitle -match 'Нейрополис') -or [DateTime]::UtcNow -gt $deadline)
            if ($p.MainWindowHandle -eq 0 -or $p.MainWindowTitle -notmatch 'Нейрополис') { throw 'No expected native window.' }
            if (-not $p.CloseMainWindow()) { throw 'Could not close the native window normally.' }
            if (-not $p.WaitForExit(15000)) { throw 'Shell did not exit after closing its window.' }
        } elseif (-not $p.WaitForExit(90000)) { throw 'Electron QA exceeded its deadline.' }
        if ($p.ExitCode -ne 0) { throw "Electron exited $($p.ExitCode)" }
    } finally {
        if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue }
        $p.Dispose()
    }
}
try {
    $zip = Join-Path $build "NeuropolisManager-win-$Architecture.zip"
    $expected = ((Get-Content -LiteralPath "$zip.sha256" -Raw).Trim() -split '\s+')[0]
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw 'Package ZIP hash mismatch.' }
    $relocated = Join-Path $out 'Проверка переноса с пробелами'
    Expand-Archive -LiteralPath $zip -DestinationPath $relocated
    $dist = Join-Path $relocated "NeuropolisManager-win-$Architecture"
    $manifest = Join-Path $dist 'SHA256SUMS.txt'
    $seen = @{}
    foreach ($line in (Get-Content -LiteralPath $manifest)) {
        if ($line -notmatch '^([a-f0-9]{64})  (.+)$') { throw 'Bad distribution manifest line.' }
        $hash = $Matches[1]; $relative = $Matches[2]
        if ($relative -match '(^|/)\.\.(/|$)|^/|:') { throw 'Unsafe manifest path.' }
        $f = Join-Path $dist $relative
        if ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne $hash) { throw "Manifest mismatch: $relative" }
        if ($seen.ContainsKey($relative)) { throw 'Duplicate distribution manifest path.' }
        $seen[$relative] = $true
    }
    $count = @(Get-ChildItem -LiteralPath $dist -Recurse -File -Force).Count
    if ($seen.Count+1 -ne $count) { throw 'Unlisted distribution files.' }
    if (Test-Path -LiteralPath (Join-Path $dist 'resources\app\qa.cjs')) { throw 'QA code was shipped.' }
    Add-Check 'MGUI-EXACT-ZIP' 'PASS' "$count files; extracted to a Unicode path with spaces; verified all SHA256 hashes."
    $exe = Join-Path $dist 'NeuropolisManager.exe'
    # Verify executable architecture directly from the PE header, even on a different host.
    $stream = [IO.File]::OpenRead($exe)
    $reader = [IO.BinaryReader]::new($stream)
    try {
        if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'Invalid DOS executable header.' }
        $stream.Position = 0x3c
        $pe = $reader.ReadUInt32()
        $stream.Position = $pe
        if ($reader.ReadUInt32() -ne 0x4550) { throw 'Invalid PE signature.' }
        $machine = $reader.ReadUInt16()
        $wanted = if ($Architecture -eq 'x64') { 0x8664 } else { 0xaa64 }
        if ($machine -ne $wanted) { throw 'PE architecture mismatch.' }
    } finally { $reader.Dispose() }
    Add-Check 'MGUI-PE-ARCH' 'PASS' ("PE machine=0x{0:x4}" -f $machine)
    if ($Architecture -eq 'arm64') {
        @{status='PASS';checks=$checks;scope='ARM64 exact ZIP/hash/PE; native ARM64 runtime NOT RUN'} |
            ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
        return
    }
    Start-Checked $exe $dist $true
    Add-Check 'MGUI-PACKAGED-EXE' 'PASS' 'Real relocated executable launched expected native window and closed normally.'
    $shortcutDir = Join-Path $out 'Desktop fixture'
    New-Item -ItemType Directory -Path $shortcutDir | Out-Null
    $script = Join-Path $dist 'Create-DesktopShortcut.ps1'
    & $script -DestinationDirectory $shortcutDir
    $link = Join-Path $shortcutDir 'Нейрополис Manager.lnk'
    $shell = New-Object -ComObject WScript.Shell
    $s = $shell.CreateShortcut($link)
    if ($s.TargetPath -ne $exe -or $s.WorkingDirectory -ne $dist -or $s.Arguments -or
        $s.IconLocation -notmatch 'neuropolis\.ico,\s*0$') { throw 'Shortcut properties mismatch.' }
    $before = (Get-FileHash -LiteralPath $link).Hash
    & $script -DestinationDirectory $shortcutDir
    if ((Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Idempotent shortcut call changed file.' }
    # Same target but different icon index must also be refused.
    $s.IconLocation = (Join-Path $dist 'resources\app\neuropolis.ico') + ',1'
    $s.Save()
    $before = (Get-FileHash -LiteralPath $link).Hash
    $denied = $false
    try { & $script -DestinationDirectory $shortcutDir } catch {
        if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
        $denied = $true
    }
    if (-not $denied -or (Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Different icon overwritten.' }
    $s.IconLocation = (Join-Path $dist 'resources\app\neuropolis.ico') + ',0'
    $s.TargetPath = Join-Path $env:WINDIR 'System32\notepad.exe'
    $s.Save()
    $before = (Get-FileHash -LiteralPath $link).Hash
    $denied = $false
    try { & $script -DestinationDirectory $shortcutDir } catch {
        if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
        $denied = $true
    }
    if (-not $denied -or (Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Unrelated shortcut overwritten.' }
    Add-Check 'MGUI-SHORTCUT-NEGATIVE' 'PASS' 'Target, working directory, icon, idempotency and refusal to overwrite different icon/target verified.'
    $fixture = Join-Path $out 'ui-fixture'
    Copy-Item -LiteralPath $dist -Destination $fixture -Recurse
    $app = Join-Path $fixture 'resources\app'
    $package = Join-Path $app 'package.json'
    $json = Get-Content -LiteralPath $package -Raw | ConvertFrom-Json
    $json.main = 'qa.cjs'
    [IO.File]::WriteAllText($package,($json | ConvertTo-Json -Depth 10),[Text.UTF8Encoding]::new($false))
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'qa\runner.cjs') -Destination (Join-Path $app 'qa.cjs')
    $env:NEUROPOLIS_MGUI_QA_DIR = $out
    Start-Checked (Join-Path $fixture 'NeuropolisManager.exe') $fixture $false
    $ui = Get-Content -LiteralPath (Join-Path $out 'ui-results.json') -Raw | ConvertFrom-Json
    if ($ui.status -ne 'PASS' -or @($ui.results).Count -ne 6) { throw 'UI QA missing or incomplete.' }
    Add-Check 'MGUI-UI-FIXTURE' 'PASS' 'Six real Electron renderer/window checks; actual screenshots in evidence.'
    @{status='PASS';checks=$checks;scope='Windows x64; actual ZIP and synthetic UI; production NOT RUN'} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
} catch {
    @{status='FAIL';checks=$checks;error=$_.Exception.Message} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
    throw
}
