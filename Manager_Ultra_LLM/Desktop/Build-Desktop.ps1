# Build an independent, portable Manager UI from a digest-pinned official Electron release.
# No installation, registry/task/firewall changes, Manager config access or model operations.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][ValidateSet('x64','arm64')][string]$Architecture,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [string]$ElectronArchive
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$version = '45.5.0'
$digests = @{
    x64 = '20155c8b8aa5b1f575f3757bdf21490e0bac2f19a65a26ce9ba99bcf9f2c69bd'
    arm64 = '5b00f9a9fb4dff9ce448b7ff33eae14af9318b3207f7a66170254cd541becd48'
}
$out = [IO.Path]::GetFullPath($OutputDirectory)
if (Test-Path -LiteralPath $out) { throw 'Output must be a new directory; refusing replacement.' }
New-Item -ItemType Directory -Path $out | Out-Null
$download = Join-Path $out "electron-v$version-win32-$Architecture.zip"
if ($ElectronArchive) {
    $archive = (Resolve-Path -LiteralPath $ElectronArchive).Path
} else {
    $uri = "https://github.com/electron/electron/releases/download/v$version/electron-v$version-win32-$Architecture.zip"
    Invoke-WebRequest -Uri $uri -OutFile $download
    $archive = $download
}
$actual = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()
if ($actual -ne $digests[$Architecture]) { throw 'Electron archive SHA-256 mismatch.' }
$dist = Join-Path $out "NeuropolisManager-win-$Architecture"
Expand-Archive -LiteralPath $archive -DestinationPath $dist
Rename-Item -LiteralPath (Join-Path $dist 'electron.exe') -NewName 'NeuropolisManager.exe'
$resources = Join-Path $dist 'resources'
$app = Join-Path $resources 'app'
if (Test-Path -LiteralPath $app) { throw 'Unexpected app directory in vendor runtime.' }
New-Item -ItemType Directory -Path $app,(Join-Path $app 'ui') | Out-Null
foreach ($name in @('package.json','main.cjs','window.cjs','observation.cjs','snapshot-transport.cjs','setup-draft.cjs','setup-folders.cjs','preload.cjs','neuropolis.ico')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $app $name)
}
foreach ($name in @('index.html','manager.css','manager.js')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot "ui\$name") -Destination (Join-Path $app "ui\$name")
}
foreach ($name in @('Create-DesktopShortcut.ps1','Install-Shortcut.cmd')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $name) -Destination (Join-Path $dist $name)
}
# Retain vendor licenses and all vendor runtime dependencies. The icon in the
# window and desktop link is ours; the embedded vendor PE icon is unchanged.
$manifest = Join-Path $dist 'SHA256SUMS.txt'
$lines = foreach ($f in (Get-ChildItem -LiteralPath $dist -Recurse -File -Force | Sort-Object FullName)) {
    $relative = $f.FullName.Substring($dist.Length+1).Replace('\','/')
    '{0}  {1}' -f (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash.ToLowerInvariant(),$relative
}
[IO.File]::WriteAllLines($manifest,[string[]]$lines,[Text.UTF8Encoding]::new($false))
$zip = Join-Path $out "NeuropolisManager-win-$Architecture.zip"
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($dist,$zip,[IO.Compression.CompressionLevel]::Optimal,$true)
$zipHash = (Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash.ToLowerInvariant()
[IO.File]::WriteAllText("$zip.sha256",("$zipHash  "+[IO.Path]::GetFileName($zip)+[Environment]::NewLine))
$source = $env:GITHUB_SHA
if (-not $source) { $source = 'local-unattested' }
@{ source_sha=$source; architecture=$Architecture; electron=$version; electron_sha256=$actual
   zip_sha256=$zipHash; scope='MGUI-03A.2 isolated draft and explicit folder chooser; default core unbound; not Manager installer; no project signing' } |
    ConvertTo-Json | Set-Content -LiteralPath (Join-Path $out 'build.json') -Encoding UTF8
if (-not $ElectronArchive) { Remove-Item -LiteralPath $download }
Write-Output ("DESKTOP_BUILD_PASS="+$dist)
