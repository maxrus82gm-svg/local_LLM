$files = @(Get-ChildItem Manager_Ultra_LLM/Desktop -Recurse -File -Filter *.ps1)
if ($files.Count -lt 3) { throw 'PowerShell sources missing.' }
foreach ($file in $files) {
  $tokens = $null
  $errors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile($file.FullName,[ref]$tokens,[ref]$errors)
  if ($errors.Count -ne 0) { throw ("PowerShell syntax: " + $file.Name + ": " + ($errors.Message -join '; ')) }
}
# Negative oracle: malformed PowerShell must produce parser errors.
$tokens = $null
$errors = $null
[void][System.Management.Automation.Language.Parser]::ParseInput('if ($true { Write-Output 1 }',[ref]$tokens,[ref]$errors)
if ($errors.Count -eq 0) { throw 'Parser negative control missed invalid syntax.' }
@{status='PASS';parsed=$files.Count;negative='invalid syntax rejected'} | ConvertTo-Json | Set-Content Test/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/ci-extra/parser-results.json
