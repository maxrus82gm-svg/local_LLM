# Owner-run once, on the computer where Ultra LLM Client will be installed.
# Does not create tokens, connect to a server, or open a network port.
param([string]$TargetDirectory = (Join-Path $env:LOCALAPPDATA 'UltraLLM\Client'))
$ErrorActionPreference = 'Stop'
$target = [IO.Path]::GetFullPath($TargetDirectory)
if (Test-Path -LiteralPath $target) {
    $items = @(Get-ChildItem -LiteralPath $target -Force)
    if ($items.Count -gt 0) {
        throw "Existing private directory has content: review manually; refusing ACL changes"
    }
} else {
    New-Item -ItemType Directory -Path $target -Force -ErrorAction Stop | Out-Null
}
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
& icacls.exe $target '/inheritance:r' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Failed to remove inherited ACLs' }
& icacls.exe $target '/grant:r' ("*" + $sid + ":(OI)(CI)F") '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Failed to install private ACL' }
# Only a newly prepared empty profile: set the owner alone, without
# rewriting the security descriptor or requesting SeSecurityPrivilege.
# Elevated Windows tokens may default to Administrators as owner.
& icacls.exe $target '/setowner' ("*" + $sid) | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Failed to set private directory owner' }
$acl = Get-Acl -LiteralPath $target
if ($acl.GetOwner([Security.Principal.SecurityIdentifier]).Value -ne $sid) {throw 'Private directory owner mismatch'}
if (-not $acl.AreAccessRulesProtected) { throw 'ACL inheritance still enabled' }
Write-Output "PRIVATE_CLIENT_DIRECTORY_READY"
Write-Output $target
