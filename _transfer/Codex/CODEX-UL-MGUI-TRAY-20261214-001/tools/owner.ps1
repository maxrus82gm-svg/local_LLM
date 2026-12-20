param([string]$Build,[string]$Case)
$ErrorActionPreference='Stop'
$t=Split-Path -Parent $PSScriptRoot
$dist=Join-Path $t "$Build/NeuropolisManager-win-x64"
$out=Join-Path $t $Case
$exe=Join-Path $dist 'NeuropolisManager.exe'
$icon=Join-Path $dist 'resources/app/neuropolis.ico'
$profile=Join-Path $out 'profile'
$standard=Join-Path $out 'standard'
if(Test-Path -LiteralPath $out){throw 'Use a new owner QA path'}
New-Item -ItemType Directory -Path $profile,$standard |Out-Null
& "$dist/Create-DesktopShortcut.ps1" -DestinationDirectory $standard
# Separate, test-only direct shortcut. The actual installer and no-argument links are unchanged.
$link=Join-Path $out 'Нейрополис Manager.lnk'
$arg='--user-data-dir="'+$profile+'"'
$method=[Neuropolis.ManagerDesktop.NativeShortcut]::CreateNew($link,$exe,$dist,$icon,0,$arg,'Нейрополис Manager · тест трея, отдельный профиль')
$item=[Neuropolis.ManagerDesktop.NativeShortcut]::Read($link)
if(-not [Neuropolis.ManagerDesktop.NativeShortcut]::Matches($item,$exe,$dist,$icon,0,$arg)){throw 'Invalid QA shortcut'}
if ($env:NEUROPOLIS_DEV_PROFILE) {throw 'Do not override the shortcut profile'}
$hash=(Get-FileHash $link).Hash
@{readback='PASS';method=$method;file=$link;target=$item.Target;cwd=$item.WorkingDirectory;icon=$item.Icon;iconIndex=$item.IconIndex;arguments=$item.Arguments;sha256=$hash} |
    ConvertTo-Json | Set-Content "$out/link.json" -Encoding UTF8
python.exe -B "$t/tools/owner.py" $Build $Case
if ($LASTEXITCODE) { exit $LASTEXITCODE }
if($hash -ne (Get-FileHash $link).Hash){throw 'Link changed on launch'}
Write-Output 'OWNER_LINK_PASS direct test link, explicit user-data-dir, profile confirmed'
