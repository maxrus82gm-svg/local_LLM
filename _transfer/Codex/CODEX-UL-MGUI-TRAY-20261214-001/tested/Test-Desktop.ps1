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
$env:NEUROPOLIS_DEV_PROFILE = Join-Path $out 'smoke-profile'
New-Item -ItemType Directory -Path $env:NEUROPOLIS_DEV_PROFILE | Out-Null
$checks = [Collections.Generic.List[object]]::new()
function Add-Check([string]$Id,[string]$Status,[string]$Detail) {
    $checks.Add(@{id=$Id;status=$Status;detail=$Detail})
}
function Assert-UiResult($Ui) {
    $required = @(
        'MGUI-NATIVE-SHELL'
        'MGUI-NORMAL-FAIL-CLOSED'
        'MGUI-SECURITY-NEGATIVE'
        'MGUI-NAVIGATION'
        'MGUI-PREVIEW-ISOLATION'
        'MGUI-RESIZE-AND-ZOOM'
        'MGUI-OBSERVATION-READ-ONLY'
        'MGUI-SETUP-DRAFT-IPC'
        'MGUI-SETUP-FOLDER-PICKER'
        'MGUI-SHORTCUT-INDEPENDENT-READBACK'
    )
    if ($null -eq $Ui -or $Ui.status -cne 'PASS' -or
        @($Ui.results).Count -ne $required.Count) {
        throw 'UI QA report missing, failed or unexpected result count.'
    }
    foreach ($id in $required) {
        $matches = @($Ui.results | Where-Object { $_.id -ceq $id })
        if ($matches.Count -ne 1 -or $matches[0].status -cne 'PASS') {
            throw ('Required UI QA result missing, duplicated or not PASS: ' + $id)
        }
    }
}
function Start-Checked([string]$Exe,[string]$Working,[bool]$WaitForWindow) {
    if ($WaitForWindow) {
        # ShellExecuteEx returns a handle for both direct and real Shell-link
        # launches. Never equate CloseMainWindow or forced cleanup with exit.
        $kind = if ($Working) { 'exe' } else { 'lnk' }
        $report = Join-Path $out "tray-$kind-results.json"
        & python.exe -I -B (Join-Path $PSScriptRoot 'qa/tray_windows.py') $Exe $dist $report
        if ($LASTEXITCODE -ne 0) { throw "Packaged $kind window lifecycle failed." }
        $result = Get-Content -LiteralPath $report -Raw | ConvertFrom-Json
        $expectedCycles = if ($Working) { 1 } else { 10 }
        if ($result.status -cne 'PASS' -or $result.launch -cne $kind -or
            $result.explicit_exit -ne 0 -or $result.cycles.Count -ne $expectedCycles -or
            $result.negative.Count -ne 5) { throw "Incomplete lifecycle evidence for $kind" }
        foreach ($row in $result.cycles) {
            if ($row.hidden.visible -ne $false -or $row.shown.visible -ne $true -or
                $row.hidden.hwnd -ne $result.start.hwnd -or $row.shown.hwnd -ne $result.start.hwnd -or
                $row.hidden.pid -ne $result.initial_pid -or $row.shown.pid -ne $result.initial_pid) {
                throw "Window or process identity lost for $kind"
            }
        }
        if ($kind -eq 'lnk' -and ($result.cold_burst.launches.Count -ne 3 -or
            $result.cold_burst.exited -ne 3)) { throw 'Cold launch race not verified.' }
        # Check only the freshly extracted directory. No process termination.
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        do {
            $left = @(Get-Process -Name 'NeuropolisManager','python' -ErrorAction SilentlyContinue |
                Where-Object { $_.Path -and $_.Path.StartsWith($dist + '\',[StringComparison]::OrdinalIgnoreCase) })
            if ($left.Count -eq 0) { break }
            Start-Sleep -Milliseconds 100
        } while ([DateTime]::UtcNow -lt $deadline)
        if ($left.Count) { throw 'Shell or child process still running in the relocated package.' }
        Write-Output "TRAY_WINDOW_PASS $kind cycles=$expectedCycles processes_remaining=0 explorer=$($result.shell_registration)"
        return
    }
    $p = Start-Process -FilePath $Exe -WorkingDirectory $Working -PassThru
    if ($null -eq $p) { throw 'Launch did not return an owned process handle.' }
    try {
        # A cold fixture can spend most of the former 90 s total just loading
        # Electron and its renderer. Time each milestone once. Repeated writes,
        # individual assertions and retries never reset the budget.
        $clock=[Diagnostics.Stopwatch]::StartNew()
        $phase=0
        $since=0
        $active='process startup'
        $progress=Join-Path $out 'ui-progress.json'
        while (!$p.WaitForExit(200)) {
            $snapshot=$null
            if (Test-Path -LiteralPath $progress) {
                try { $snapshot=Get-Content -Raw -LiteralPath $progress | ConvertFrom-Json } catch { $snapshot=$null }
            }
            if ($snapshot -and $snapshot.pid -eq $p.Id) {
                $active=$snapshot.active
                $reached=@($snapshot.stages.phase)
                $next=if ($reached -contains 'window') { 3 } elseif ($reached -contains 'electron-ready') { 2 } elseif ($reached -contains 'main') { 1 } else { 0 }
                if ($next -gt $phase) { $phase=$next; $since=$clock.ElapsedMilliseconds }
            }
            if ($clock.ElapsedMilliseconds-$since -gt 90000) { throw "Electron QA stalled at $active (phase $phase)" }
        }
        $elapsed=$clock.ElapsedMilliseconds
        @{elapsed_ms=$elapsed;former_total_90s_met=($elapsed -le 90000);exit=$p.ExitCode} |
            ConvertTo-Json | Set-Content -LiteralPath (Join-Path $out 'ui-timing.json') -Encoding UTF8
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
    $pythonFile=Join-Path $dist 'resources\python\python.exe'
    $reader=[IO.BinaryReader]::new([IO.File]::OpenRead($pythonFile))
    try {
        if ($reader.ReadUInt16() -ne 0x5a4d) { throw 'Bad Python DOS header' }
        $reader.BaseStream.Position=0x3c
        $reader.BaseStream.Position=$reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne $wanted) { throw 'Wrong Python PE architecture' }
    } finally { $reader.Dispose() }
    Add-Check 'MGUI-PYTHON-PE' 'PASS' 'Bundled interpreter PE matches Electron architecture'
    if ($Architecture -eq 'arm64') {
        @{status='PASS';checks=$checks;scope='ARM64 exact ZIP/hash/PE; native ARM64 runtime NOT RUN'} |
            ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
        return
    }
    $runtime=Join-Path $dist 'resources\python'
    & (Join-Path $runtime 'python.exe') -I -B -c "import sys,ssl,sqlite3,desktop_host,live_manager; assert sys.flags.isolated and sys.version_info[:3]==(3,13,17)"
    if ($LASTEXITCODE -ne 0) { throw 'Packaged Python smoke failed.' }
    Add-Check 'MGUI-PYTHON-CORE' 'PASS' 'Isolated CPython imports TLS, SQLite and real Manager'
    & node.exe --test (Join-Path $PSScriptRoot 'qa/tray.test.cjs')
    if ($LASTEXITCODE -ne 0) { throw 'Tray controller regression failed.' }
    Start-Checked $exe $dist $true
    Add-Check 'MGUI-PACKAGED-EXE' 'PASS' 'Relocated EXE: close hid the same native window, relaunch restored it and explicit tray exit succeeded.'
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
    # #191 proved WScript.Shell cannot set the controlled Unicode target and
    # disagrees on readback of native-created links. Keep its field-by-field
    # observations, but gate on a separate Electron/Chromium Unicode reader,
    # byte-preservation tests and a real Shell launch of the positive link.
    $shortcutFixtures = [Collections.Generic.List[object]]::new()
    $legacyReads = [Collections.Generic.List[object]]::new()
    $ico = Join-Path $dist 'resources\app\neuropolis.ico'
    function Record-LinkFixture([string]$Id,[string]$File,[string]$Target,[string]$Cwd,[string]$Icon,[int]$Index,[string]$Arguments,[bool]$Valid) {
        $shortcutFixtures.Add(@{id=$Id;path=$File;target=$Target;cwd=$Cwd;icon=$Icon;iconIndex=$Index;args=$Arguments;valid=$Valid})
        if (-not $Valid) { return }
        $row = @{id=$Id;status='FAIL'}
        try {
            $oldShell = New-Object -ComObject WScript.Shell
            $oldLink = $oldShell.CreateShortcut($File)
            $row.targetMatches = ($oldLink.TargetPath -eq $Target)
            $row.cwdMatches = ($oldLink.WorkingDirectory -eq $Cwd)
            $row.argsMatch = (([string]$oldLink.Arguments) -ceq $Arguments)
            $row.iconMatches = (($oldLink.IconLocation -replace ',\s*\d+$','') -eq $Icon)
            $row.iconIndexMatches = ($oldLink.IconLocation -match (',\s*' + $Index + '$'))
            if ($row.targetMatches -and $row.cwdMatches -and $row.argsMatch -and $row.iconMatches -and $row.iconIndexMatches) { $row.status='PASS' }
        } catch { $row.error=$_.Exception.Message }
        $legacyReads.Add($row)
    }
    # Actual Windows PowerShell -File host from Install-Shortcut.cmd.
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
        $legacyResult.stage = 'legacy link existence and idempotence'
        $legacyLink = Join-Path $legacyDir 'Нейрополис Manager.lnk'
        if (-not (Test-Path -LiteralPath $legacyLink -PathType Leaf)) { throw 'Legacy host did not create a shortcut.' }
        Record-LinkFixture 'windows-powershell' $legacyLink $exe $dist $ico 0 '' $true
        $legacyResult.method = ($legacyOutput | Out-String).Trim()
        $legacyBefore = (Get-FileHash -LiteralPath $legacyLink).Hash
        $repeatOutput = @(& $legacyExe -NoProfile -NonInteractive -File $legacyScript -DestinationDirectory $legacyDir 2>&1)
        if ($LASTEXITCODE -ne 0 -or ($repeatOutput | Out-String) -notmatch 'DESKTOP_SHORTCUT_ALREADY_VALID' -or
            (Get-FileHash -LiteralPath $legacyLink).Hash -ne $legacyBefore) { throw 'Legacy host idempotence failed.' }
        $legacyResult.status = 'PASS'
        $legacyResult.detail = 'Windows PowerShell -File created and rechecked the link; independent properties verified by separate gate.'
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
        if (-not (Test-Path -LiteralPath $link -PathType Leaf)) { throw 'Current host did not create a shortcut.' }
        Record-LinkFixture 'pwsh' $link $exe $dist $ico 0 '' $true
        $before = (Get-FileHash -LiteralPath $link).Hash
        $again = @(& $script -DestinationDirectory $shortcutDir)
        if (($again | Out-String) -notmatch 'DESKTOP_SHORTCUT_ALREADY_VALID' -or
            (Get-FileHash -LiteralPath $link).Hash -ne $before) { throw 'Idempotent shortcut call changed file.' }
        # Keep each actual link for independent readback after the refusal.
        foreach ($negative in @(
            @{id='wrong-icon';target=$exe;index=1;args=''},
            @{id='wrong-target';target=(Join-Path $env:WINDIR 'System32\cmd.exe');index=0;args=''},
            @{id='wrong-arguments';target=$exe;index=0;args='--fixture-only'}
        )) {
            $negativeDir = Join-Path $out $negative.id
            New-Item -ItemType Directory -Path $negativeDir | Out-Null
            $badLink = Join-Path $negativeDir 'Нейрополис Manager.lnk'
            $null = [Neuropolis.ManagerDesktop.NativeShortcut]::CreateNew($badLink,$negative.target,$dist,$ico,$negative.index,$negative.args,'QA fixture only')
            Record-LinkFixture $negative.id $badLink $negative.target $dist $ico $negative.index $negative.args $true
            $before = (Get-FileHash -LiteralPath $badLink).Hash
            $denied = $false
            try { & $script -DestinationDirectory $negativeDir } catch {
                if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
                $denied = $true
            }
            if (-not $denied -or (Get-FileHash -LiteralPath $badLink).Hash -ne $before) {
                throw ('Existing shortcut overwritten: ' + $negative.id)
            }
        }
        $malformedDir = Join-Path $out 'malformed-link'
        New-Item -ItemType Directory -Path $malformedDir | Out-Null
        $malformedLink = Join-Path $malformedDir 'Нейрополис Manager.lnk'
        [IO.File]::WriteAllText($malformedLink,'not a Shell link')
        Record-LinkFixture 'malformed' $malformedLink '' '' '' 0 '' $false
        $before = (Get-FileHash -LiteralPath $malformedLink).Hash
        $denied = $false
        try { & $script -DestinationDirectory $malformedDir } catch {
            if ($_.Exception.Message -notmatch 'Ярлык уже существует') { throw }
            $denied = $true
        }
        if (-not $denied -or (Get-FileHash -LiteralPath $malformedLink).Hash -ne $before) { throw 'Malformed link overwritten.' }
        if (@(Get-ChildItem -LiteralPath $out -Recurse -Force -Filter '.neuropolis-*.lnk').Count -ne 0) { throw 'Temporary shortcut leaked.' }
        Add-Check 'MGUI-SHORTCUT-NEGATIVE' 'PASS' 'Both positive host creation/idempotence gates plus wrong icon/target/arguments and malformed link refusal, byte preservation and temp cleanup; separate independent properties gate required.'
    } catch {
        $shortcutError = $_.Exception.Message
        Add-Check 'MGUI-SHORTCUT-NEGATIVE' 'FAIL' $shortcutError
    }
    @{fixtures=$shortcutFixtures;legacyReadback=$legacyReads;scope='isolated fixture; legacy WScript readback diagnostic only'} |
        ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $out 'shortcut-fixtures-results.json') -Encoding UTF8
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
    Assert-UiResult $ui
    Add-Check 'MGUI-UI-FIXTURE' 'PASS' 'All ten required Electron checks passed individually, including setup draft, folder selection and independent shortcut readback; actual screenshots in evidence.'
    Add-Check 'MGUI-SHORTCUT-INDEPENDENT-READBACK' 'PASS' 'Electron shell.readShortcutLink verified all five real links and rejected malformed link.'
    if ($shortcutError -or $legacyResult.status -ne 'PASS') {
        throw ('Shortcut QA failed: current host=' + $shortcutError + '; Windows PowerShell=' + $legacyResult.status + ' (' + $legacyResult.stage + ')')
    }
    # Require the verified Shell link to reactivate the same process and window.
    Start-Checked $link '' $true
    Add-Check 'MGUI-SHORTCUT-LAUNCH' 'PASS' 'Verified .lnk: 10 hide/return cycles, same HWND and PID, explicit exit.'
    Add-Check 'MGUI-TRAY-WINDOW' 'PASS' 'Native callbacks, cold burst, negative controls and process cleanup. See tray-*-results.json for Explorer availability. Physical mouse NOT RUN.'
    @{status='PASS';checks=$checks;scope='Windows x64; actual ZIP and synthetic UI; production NOT RUN'} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
} catch {
    @{status='FAIL';checks=$checks;error=$_.Exception.Message} |
        ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $out 'package-results.json') -Encoding UTF8
    throw
}
