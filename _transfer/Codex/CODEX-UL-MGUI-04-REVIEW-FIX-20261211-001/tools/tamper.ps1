$fake = Join-Path $env:GITHUB_WORKSPACE 'Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra/tampered.zip'
[IO.File]::WriteAllText($fake,'not an Electron archive')
$denied = $false
try {
  & Manager_Ultra_LLM/Desktop/Build-Desktop.ps1 -Architecture 'x64' -OutputDirectory Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra/negative -ElectronArchive $fake
} catch {
  if ($_.Exception.Message -notmatch 'SHA-256 mismatch') { throw }
  $denied = $true
}
if (-not $denied -or @(Get-ChildItem Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra/negative -Recurse -Filter *.exe).Count) { throw 'Hash negative control failed.' }
@{status='PASS';negative='tampered vendor archive rejected before extraction'} | ConvertTo-Json | Set-Content Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra/hash-negative.json
