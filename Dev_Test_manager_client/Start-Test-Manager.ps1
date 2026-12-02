$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=$PSScriptRoot
$src=Get-Content -LiteralPath (Join-Path $root 'SOURCE.json') -Raw | ConvertFrom-Json
if ($src.source_commit -notmatch '^[0-9a-f]{40}$') { throw 'Invalid source pin' }
$out=Join-Path $root ('.runtime\'+$src.source_commit+'-x64')
$dist=Join-Path $out 'NeuropolisManager-win-x64'
$exe=Join-Path $dist 'NeuropolisManager.exe'
$app=Join-Path $dist 'resources\app'
$marker=Get-Content -LiteralPath (Join-Path $out 'dev-overlay.json') -Raw | ConvertFrom-Json
if ($marker.source_sha -ne $src.source_commit) { throw 'Wrong runtime source' }
foreach($pair in @(@('package.json',$marker.package_sha256),@('dev-bootstrap.cjs',$marker.bootstrap_sha256),@('main.cjs',$marker.main_sha256))) {
 if ((Get-FileHash -LiteralPath (Join-Path $app $pair[0]) -Algorithm SHA256).Hash -ne $pair[1]) { throw 'Runtime overlay integrity mismatch' }
}
$profiles=Join-Path $root '.profiles'
$profile=Join-Path $profiles $src.source_commit
foreach($p in @($root,(Join-Path $root '.runtime'),$out,$dist,$profiles,$profile)) { if ((Test-Path -LiteralPath $p) -and ((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Reparse point refused' } }
New-Item -ItemType Directory -Path $profile -Force | Out-Null
$env:NEUROPOLIS_DEV_PROFILE=$profile
$proc=Start-Process -FilePath $exe -WorkingDirectory $dist -PassThru
Write-Output ('DEV_PID='+$proc.Id)
