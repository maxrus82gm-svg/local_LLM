[CmdletBinding()]
param()
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$task=Split-Path -Parent $PSScriptRoot
$desktop=Join-Path (Get-Location).Path 'Manager_Ultra_LLM/Desktop'
if ($task -ne (Join-Path (Get-Location).Path 'Test/CODEX-UL-MGUI-TRAY-20261214-001')) {throw 'Unexpected QA root'}
$files=@(Get-ChildItem -LiteralPath $desktop -Recurse -File -Include '*.cjs','*.js')
if (!$files.Count) { throw 'JavaScript inventory empty' }
foreach ($file in $files) {
    node --check $file.FullName
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
Write-Output "Node syntax PASS $($files.Count)"
$files = @(Get-ChildItem -LiteralPath $desktop -Recurse -File -Filter '*.ps1')
if ($files.Count -lt 3) { throw 'PowerShell sources missing.' }
foreach ($file in $files) {
    $tokens=$null
    $errors=$null
    [void][System.Management.Automation.Language.Parser]::ParseFile($file.FullName,[ref]$tokens,[ref]$errors)
    if ($errors.Count -ne 0) { throw ("PowerShell syntax: " + $file.Name + ": " + ($errors.Message -join '; ')) }
}
$tokens=$null
$errors=$null
[void][System.Management.Automation.Language.Parser]::ParseInput('if ($true { Write-Output 1 }',[ref]$tokens,[ref]$errors)
if ($errors.Count -eq 0) { throw 'Parser negative control missed invalid syntax.' }
Write-Output "PowerShell parser PASS $($files.Count), invalid syntax rejected"
$fake=Join-Path $task 'inputs/second-tampered.zip'
if (Test-Path -LiteralPath $fake) { throw 'Input already exists' }
[IO.File]::WriteAllText($fake,'not an Electron archive')
$negative=Join-Path $task 'negativeFinal'
$denied=$false
try {
    & (Join-Path $desktop 'Build-Desktop.ps1') -Architecture x64 -OutputDirectory $negative -ElectronArchive $fake -PythonArchive $fake
} catch {
    if ($_.Exception.Message -notmatch 'SHA-256 mismatch') { throw }
    $denied=$true
}
if (-not $denied -or @(Get-ChildItem -LiteralPath $negative -Recurse -Filter '*.exe').Count) { throw 'Hash negative control failed.' }
Write-Output 'Tampered archive rejected before extraction PASS'
