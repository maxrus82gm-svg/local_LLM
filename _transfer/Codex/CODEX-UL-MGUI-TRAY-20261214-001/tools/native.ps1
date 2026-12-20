param([string]$Build,[string]$Case)
$ErrorActionPreference='Stop'
$t=Split-Path -Parent $PSScriptRoot
$dist=Join-Path $t "$Build/NeuropolisManager-win-x64"
$out=Join-Path $t $Case
$env:NEUROPOLIS_DEV_PROFILE=Join-Path $out 'profile'
New-Item -ItemType Directory -Path $env:NEUROPOLIS_DEV_PROFILE | Out-Null
& "$dist/Create-DesktopShortcut.ps1" -DestinationDirectory $out
python.exe -I -B Manager_Ultra_LLM/Desktop/qa/tray_windows.py "$out/Нейрополис Manager.lnk" $dist "$out/tray-results.json"
exit $LASTEXITCODE
