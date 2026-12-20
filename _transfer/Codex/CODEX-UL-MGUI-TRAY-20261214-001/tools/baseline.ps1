$ErrorActionPreference='Stop'
$root=Split-Path -Parent $PSScriptRoot
$dist=Join-Path $root 'base/NeuropolisManager-win-x64'
$out=Join-Path $root 'original'
New-Item -ItemType Directory -Path $out | Out-Null
$env:NEUROPOLIS_DEV_PROFILE=Join-Path $out 'profile'
New-Item -ItemType Directory -Path $env:NEUROPOLIS_DEV_PROFILE | Out-Null
& "$dist/Create-DesktopShortcut.ps1" -DestinationDirectory $out
$link=Join-Path $out 'Нейрополис Manager.lnk'
function Start-OwnedShell {
  $p=Start-Process -FilePath $link -PassThru
  $until=[DateTime]::UtcNow.AddSeconds(35)
  do {
    Start-Sleep -Milliseconds 150
    $p.Refresh()
    if($p.HasExited -or [DateTime]::UtcNow -gt $until){throw 'Original window not available'}
  } until ($p.MainWindowTitle -match 'Нейрополис' -and $p.MainWindowHandle -ne 0)
  if($p.Path -ne "$dist\NeuropolisManager.exe"){throw 'Unexpected executable'}
  return $p
}
$x=Start-OwnedShell
$first=$x.MainWindowHandle.ToInt64()
$again=Start-Process -FilePath $link -PassThru
$secondExit=$again.WaitForExit(15000)
$x.Refresh()
$sameVisible=($x.MainWindowHandle.ToInt64() -eq $first)
if(-not $x.CloseMainWindow()){throw 'CloseMainWindow failed'}
$exit=$x.WaitForExit(15000)
if(-not $exit){throw 'Old expectation was not reproduced'}
$y=Start-OwnedShell
$next=$y.MainWindowHandle.ToInt64()
if(-not $y.CloseMainWindow() -or -not $y.WaitForExit(15000)){throw 'Relaunch cleanup failed'}
$row=@{original_pid=$x.Id; hwnd=$first; visible_relaunch_exit=$secondExit; visible_same=$sameVisible; exited_on_close=$exit; exit_code=$x.ExitCode; reopened_pid=$y.Id; new_hwnd=$next; original_window_preserved=($y.Id -eq $x.Id -and $first -eq $next); final_exit=$y.ExitCode}
$row | ConvertTo-Json | Set-Content -LiteralPath "$out/result.json"
$row | ConvertTo-Json -Compress
if ($exit -or -not $row.original_window_preserved) {throw 'RED: close exited the shell and shortcut opened a new window'}
