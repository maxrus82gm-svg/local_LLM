[CmdletBinding(DefaultParameterSetName='Current')]
param(
 [Parameter(ParameterSetName='Current')][string]$OutputDirectory,
 [Parameter(ParameterSetName='Current')][string]$ElectronArchive,
 [Parameter(ParameterSetName='Current')][string]$PythonArchive,
 [Parameter(ParameterSetName='Current')][ValidateSet('x64','arm64')][string]$Architecture='x64',
 [Parameter(ParameterSetName='Legacy',Mandatory)][switch]$Legacy196
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$root=$PSScriptRoot
if (!$Legacy196) {
    if (!$OutputDirectory) { $OutputDirectory=Join-Path $root ".runtime\current-$Architecture" }
    $OutputDirectory=[IO.Path]::GetFullPath($OutputDirectory)
    $env:TEMP=$env:TMP=Join-Path ([IO.Path]::GetDirectoryName($OutputDirectory)) 'scratch'
    foreach ($path in @($OutputDirectory,$env:TEMP)) {
        $node=[IO.DirectoryInfo]::new($path)
        while ($node) {
            if ($node.Exists -and ($node.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Reparse path refused' }
            $node=$node.Parent
        }
    }
    New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
    & (Join-Path $root '..\Manager_Ultra_LLM\Desktop\Build-Desktop.ps1') -Architecture $Architecture -OutputDirectory $OutputDirectory -ElectronArchive $ElectronArchive -PythonArchive $PythonArchive
    return
}
$src=Get-Content -LiteralPath (Join-Path $root 'SOURCE.json') -Raw | ConvertFrom-Json
if ($src.source_commit -notmatch '^[0-9a-f]{40}$') { throw 'Invalid source pin' }
$runtime=Join-Path $root '.runtime'
foreach($p in @($root,$runtime)) { if ((Test-Path -LiteralPath $p) -and ((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Reparse point refused' } }
$out=Join-Path $runtime ($src.source_commit+'-x64')
if (Test-Path -LiteralPath $out) { throw 'Build destination already exists; no overwrite.' }
New-Item -ItemType Directory -Path $runtime -Force | Out-Null
$scratch=Join-Path $runtime ('scratch-'+[Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
$env:TEMP=$scratch
$env:TMP=$scratch
$env:GITHUB_SHA=$src.source_commit
$archive=Join-Path $scratch 'electron-v45.5.0-win32-x64.zip'
$url='https://github.com/electron/electron/releases/download/v45.5.0/electron-v45.5.0-win32-x64.zip'
& curl.exe --fail --location --connect-timeout 15 --max-time 300 --silent --show-error --output $archive $url
if ($LASTEXITCODE -ne 0) { throw ('Electron download failed: '+$LASTEXITCODE) }
& (Join-Path $root 'Manager\Desktop\Build-Desktop.ps1') -Architecture x64 -OutputDirectory $out -ElectronArchive $archive
$dist=Join-Path $out 'NeuropolisManager-win-x64'
$app=Join-Path $dist 'resources\app'
Copy-Item -LiteralPath (Join-Path $root 'Bootstrap\main.cjs') -Destination (Join-Path $app 'dev-bootstrap.cjs')
$pkgPath=Join-Path $app 'package.json'
$pkg=Get-Content -LiteralPath $pkgPath -Raw | ConvertFrom-Json
$pkg.name='neuropolis-manager-dev-test'
$pkg.productName='Neuropolis Manager DEV TEST'
$pkg.main='dev-bootstrap.cjs'
[IO.File]::WriteAllText($pkgPath,($pkg | ConvertTo-Json),[Text.UTF8Encoding]::new($false))
$marker=Join-Path $out 'dev-overlay.json'
$record=@{source_sha=$src.source_commit;package_sha256=(Get-FileHash -LiteralPath $pkgPath -Algorithm SHA256).Hash;bootstrap_sha256=(Get-FileHash -LiteralPath (Join-Path $app 'dev-bootstrap.cjs') -Algorithm SHA256).Hash;main_sha256=(Get-FileHash -LiteralPath (Join-Path $app 'main.cjs') -Algorithm SHA256).Hash;scope='isolated local dev overlay; original zip unchanged'}
$record | ConvertTo-Json | Set-Content -LiteralPath $marker -Encoding UTF8
Write-Output 'DEV_BUILD_READY'
