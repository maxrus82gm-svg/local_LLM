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
    # Reproduce the old dispatch-layer setter against two controlled existing
    # filesystem objects. This is diagnostic only; the native candidate must
    # still pass every positive and negative oracle below.
    $probeRows = [Collections.Generic.List[object]]::new()
    foreach ($name in @('ascii path','Кириллица и пробелы')) {
        $probeDir = Join-Path $out $name
        New-Item -ItemType Directory -Path $probeDir | Out-Null
        $probeExe = Join-Path $probeDir 'fixture.exe'
        Copy-Item -LiteralPath (Join-Path $env:WINDIR 'System32\cmd.exe') -Destination $probeExe
        $probeTarget = (Resolve-Path -LiteralPath $probeExe).ProviderPath
        $row = @{case=$name;target_exists=[IO.File]::Exists($probeTarget);path_length=$probeTarget.Length
                 target_type=$probeTarget.GetType().FullName;stage='activation';status='FAIL'}
        try {
            $probeShell = New-Object -ComObject WScript.Shell
            $row.stage = 'CreateShortcut'
            $probeLink = Join-Path $probeDir 'probe.lnk'
            $probe = $probeShell.CreateShortcut($probeLink)
            $row.stage = 'TargetPath setter'
            $probe.TargetPath = $probeTarget
            $row.stage = 'Save and readback'
            $probe.Save()
            $probeRead = $probeShell.CreateShortcut($probeLink)
            if ($probeRead.TargetPath -ne $probeTarget) { throw 'Probe target readback mismatch.' }
            $row.status = 'PASS'
        } catch {
            $cause = $_.Exception.GetBaseException()
            $row.error = $cause.Message
            $row.hresult = ('0x{0:X8}' -f $cause.HResult)
        }
        $probeRows.Add($row)
    }
    @{scope='historical WScript.Shell diagnostic only';results=$probeRows} |
        ConvertTo-Json -Depth 6 | Set-Content -LiteralPath (Join-Path $out 'shortcut-probe-results.json') -Encoding UTF8
    # Separate isolated check of the actual Windows PowerShell -File host
    # used by Install-Shortcut.cmd. Never create a link on the real desktop.
    $legacyDir = Join-Path $out 'Windows PowerShell ярлык'
    New-Item -ItemType Directory -Path $legacyDir | Out-Null
    $legacyScript = Join-Path $dist 'Create-DesktopShortcut.ps1'
    $legacyExe = Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $legacyResult = @{status='FAIL';stage='legacy host invocation';exit_code=$null;detail='Not completed'}
    try {
        $legacyOutput = @(& $legacyExe -NoProfile -NonInteractive -File $legacyScript -DestinationDirectory $legacyDir 2>&1)
        $legacyResult.exit_code = $LASTEXITCODE
        $legacyResult.detail = ($legacyOutput | Out-String).Trim()
        if ($legacyResult.exit_code -ne 0) { throw 'Windows PowerShell shortcut creation failed.' }
        $legacyResult.stage = 'legacy link readback'
        $legacyLink = Join-Path $legacyDir 'Нейрополис Manager.lnk'
        if (-not (Test-Path -LiteralPath $legacyLink -PathType Leaf)) { throw 'Legacy host did not create a shortcut.' }
        $legacyShell = New-Object -ComObject WScript.Shell
        $legacyShortcut = $legacyShell.CreateShortcut($legacyLink)
        if ($legacyShortcut.TargetPath -ne $exe -or $legacyShortcut.WorkingDirectory -ne $dist -or
            $legacyShortcut.Arguments -or $legacyShortcut.IconLocation -notmatch ',\s*0$' -or
            ($legacyShortcut.IconLocation -replace ',\s*0$','') -ne (Join-Path $dist 'resources\app\neuropolis.ico')) {
            throw 'Legacy host shortcut properties mismatch.'
        }
        $legacyResult.method = ($legacyOutput | Out-String).Trim()
        $legacyResult.stage = 'legacy idempotent invocation'
        $legacyBefore = (Get-FileHash -LiteralPath $legacyLink).Hash
        $repeatOutput = @(& $legacyExe -NoProfile -NonInteractive -File $legacyScript -DestinationDirectory $legacyDir 2>&1)
        if ($LASTEXITCODE -ne 0 -or ($repeatOutput | Out-String) -notmatch 'DESKTOP_SHORTCUT_ALREADY_VALID' -or
            (Get-FileHash -LiteralPath $legacyLink).Hash -ne $legacyBefore) { throw 'Legacy host idempotence failed.' }
        $legacyResult.status = 'PASS'
        $legacyResult.detail = 'Windows PowerShell -File created and rechecked the expected shortcut in an isolated Unicode destination.'
    } catch {
        $legacyResult.error = $_.Exception.Message
        if ($null -eq $legacyResult.exit_code) { $legacyResult.detail = 'Native invocation did not return normally.' }
    }
    $legacyResult | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $out 'shortcut-host-results.json') -Encoding UTF8
    Add-Check 'MGUI-SHORTCUT-WINDOWS-POWERSHELL' $legacyResult.status ($legacyResult.stage + ': ' + $legacyResult.detail)
    $shortcutError = $null
    try {
        $shortcutDir = Join-Path $out 'Desktop fixture'
        New-Item -ItemType Directory -Path $shortcutDir | Out-Null
        $script = Join-Path $dist 'Create-DesktopShortcut.ps1'
        & $script -DestinationDirectory $shortcutDir
        $link = Join-Path $shortcutDir 'Нейрополис Manager.lnk'
        $shell = New-Object -ComObject WScript.Shell
        $s = $shell.CreateShortcut($link)
        if ($s.TargetPath -ne $exe -or $s.WorkingDirectory -ne $dist -or $s.Arguments -or
            $s.IconLocation -notmatch ',\s*0$' -or
            ($s.IconLocation -replace ',\s*0$','') -ne (Join-Path $dist 'resources\app\neuropolis.ico')) { throw 'Shortcut properties mismatch.' }
        $before = (Get-FileHash -LiteralPath $link).Hash
        $again = @(& $script -DestinationDirectory $shortcutDir)
        if (($again | Out-String) -notmatch 'DESKTOP_SHORTCUT_ALREADY_VALID' -or
            (Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Idempotent shortcut call changed file.' }
        # Generate real negative fixtures using the native writer; independent
        # WScript property readback proves each mismatch before the refusal test.
        $ico = Join-Path $dist 'resources\app\neuropolis.ico'
        foreach ($negative in @(
            @{name='different icon index';target=$exe;index=1;args=''},
            @{name='different target';target=(Join-Path $env:WINDIR 'System32\cmd.exe');index=0;args=''},
            @{name='different arguments';target=$exe;index=0;args='--fixture-only'}
        )) {
            Remove-Item -LiteralPath $link
            $null = [Neuropolis.ManagerDesktop.NativeShortcut]::CreateNew($link,$negative.target,$dist,$ico,$negative.index,$negative.args,'QA fixture only')
            $bad = $shell.CreateShortcut($link)
            if ($bad.TargetPath -ne $negative.target -or $bad.WorkingDirectory -ne $dist -or
                ([string]$bad.Arguments) -cne ([string]$negative.args) -or
                $bad.IconLocation -notmatch (',\s*' + $negative.index + '$') -or
                ($bad.IconLocation -replace ',\s*\d+$','') -ne $ico) {
                throw ('Negative fixture property mismatch: ' + $negative.name)
            }
            $before = (Get-FileHash -LiteralPath $link).Hash
            $denied = $false
            try { & $script -DestinationDirectory $shortcutDir } catch {
                if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
                $denied = $true
            }
            if (-not $denied -or (Get-FileHash -LiteralPath $link).Hash -ne $before) {
                throw ('Existing shortcut overwritten: ' + $negative.name)
            }
        }
        # Malformed existing files must also remain byte-for-byte unchanged.
        Remove-Item -LiteralPath $link
        [IO.File]::WriteAllText($link,'not a Shell link')
        $before = (Get-FileHash -LiteralPath $link).Hash
        $denied = $false
        try { & $script -DestinationDirectory $shortcutDir } catch {
            if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
            $denied = $true
        }
        if (-not $denied -or (Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Malformed link overwritten.' }
        if (@(Get-ChildItem -LiteralPath $shortcutDir -Force -Filter '.neuropolis-*.lnk').Count -ne 0) { throw 'Temporary shortcut leaked.' }
        Add-Check 'MGUI-SHORTCUT-NEGATIVE' 'PASS' 'Target, working directory, exact icon, idempotency; wrong icon/target/arguments and malformed link refusal, byte preservation and temp cleanup verified.'
    } catch {
        $shortcutError = $_.Exception.Message
        Add-Check 'MGUI-SHORTCUT-NEGATIVE' 'FAIL' $shortcutError
    }
    # Keep independent renderer evidence, but do not turn shortcut failure into PASS.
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
    if ($shortcutError -or $legacyResult.status -ne 'PASS') {
        throw ('Shortcut QA failed: current host=' + $shortcutError + '; Windows PowerShell=' + $legacyResult.status + ' (' + $legacyResult.stage + ')')
    }
    @{status='PASS';checks=$checks;scope='Windows x64; actual ZIP and synthetic UI; production NOT RUN'} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
} catch {
    @{status='FAIL';checks=$checks;error=$_.Exception.Message} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
    throw
}
