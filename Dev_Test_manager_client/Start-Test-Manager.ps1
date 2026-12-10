[CmdletBinding(DefaultParameterSetName='Current')]
param(
 [Parameter(ParameterSetName='Current')][string]$BuildDirectory,
 [Parameter(ParameterSetName='Current')][string]$ProfileDirectory,
 [Parameter(ParameterSetName='Legacy',Mandatory)][switch]$Legacy196
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=$PSScriptRoot
if (!$Legacy196) {
    if (!$BuildDirectory) { $BuildDirectory=Join-Path $root '.runtime\current-x64' }
    if (!$ProfileDirectory) { $ProfileDirectory=Join-Path $root '.profiles\current' }
    $dist=(Resolve-Path -LiteralPath (Join-Path $BuildDirectory 'NeuropolisManager-win-x64')).Path
    $profile=[IO.Path]::GetFullPath($ProfileDirectory)
    foreach ($path in @($dist,$profile)) {
        $node=[IO.DirectoryInfo]::new($path)
        while ($node) {
            if ($node.Exists -and ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Reparse path refused' }
            $node=$node.Parent
        }
    }
    $files=@{}
    foreach ($item in (Get-ChildItem -LiteralPath $dist -Recurse -Force)) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Reparse path refused' }
        if (!$item.PSIsContainer) { $files[$item.FullName]=$true }
    }
    $manifest=Join-Path $dist 'SHA256SUMS.txt'
    $files.Remove($manifest)
    foreach ($line in (Get-Content -LiteralPath $manifest)) {
        if ($line -notmatch '^([a-f0-9]{64})  ([a-z0-9_. /-]+)$' -or $Matches[2] -match '(^|/)\.\.(/|$)|^/') { throw 'Invalid package manifest' }
        $hash=$Matches[1];$file=[IO.Path]::GetFullPath((Join-Path $dist $Matches[2]))
        if (!$files.ContainsKey($file)) { throw 'Missing or duplicate package member' }
        if ((Get-FileHash -LiteralPath $file).Hash -ne $hash) { throw 'Package integrity mismatch' }
        $files.Remove($file)
    }
    if ($files.Count) { throw 'Unlisted package member' }
    $env:NEUROPOLIS_DEV_PROFILE=$profile
    $env:TEMP=$env:TMP=Join-Path $profile 'tmp'
    $env:APPDATA=Join-Path $profile 'roaming'
    $env:LOCALAPPDATA=Join-Path $profile 'local'
    New-Item -ItemType Directory -Force -Path $env:TEMP,$env:APPDATA,$env:LOCALAPPDATA | Out-Null
    $proc=Start-Process -FilePath (Join-Path $dist 'NeuropolisManager.exe') -WorkingDirectory $dist -PassThru
    Write-Output ('DEV_PID='+$proc.Id)
    return
}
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
