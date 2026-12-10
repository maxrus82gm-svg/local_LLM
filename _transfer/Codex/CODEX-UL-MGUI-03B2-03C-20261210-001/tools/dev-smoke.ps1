param([string]$Build,[string]$Profile)
$ErrorActionPreference='Stop'
if(Test-Path $Profile){throw 'Fresh profile required'}
$result=& "$PSScriptRoot\..\..\Dev_Test_manager_client\Start-Test-Manager.ps1" -BuildDirectory $Build -ProfileDirectory $Profile
if($result -notmatch '^DEV_PID=(\d+)$'){throw 'Missing launch identity'}
$p=Get-Process -Id ([int]$Matches[1])
$handle=$p.Handle
$expected=(Resolve-Path "$Build\NeuropolisManager-win-x64\NeuropolisManager.exe").Path
if ($p.Path -ne $expected) {throw 'Wrong executable'}
$deadline=[datetime]::UtcNow.AddSeconds(35)
do {
    Start-Sleep -Milliseconds 150
    $p.Refresh()
} until (($p.MainWindowHandle -ne 0 -and (Test-Path "$Profile\manager-core-v1")) -or $p.HasExited -or [datetime]::UtcNow -gt $deadline)
if ($p.HasExited -or !$p.MainWindowHandle -or !(Test-Path "$Profile\manager-core-v1")) {throw 'No private workspace window'}
if (Test-Path "$Profile\manager-core-v1\manager.json"){throw 'Unexpected auto-configuration'}
if (!$p.CloseMainWindow()){throw 'Window close refused'}
if (!$p.WaitForExit(15000)){throw 'Window closure timed out'}
if ($p.ExitCode -ne 0){throw "Unexpected exit $($p.ExitCode)"}
"PASS dev launcher exact manifest, new empty profile, window and normal exit PID=$($p.Id)"
