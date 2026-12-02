# Test only the exact acceptance function parsed from Test-Desktop.ps1.
# No execution of packaging or installed Manager code.
[CmdletBinding()]
param([string]$Source = (Join-Path $PSScriptRoot '../Test-Desktop.ps1'))
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    (Resolve-Path -LiteralPath $Source).Path,[ref]$tokens,[ref]$errors)
if (@($errors).Count -ne 0) { throw 'PowerShell source parse error.' }
$defs = @($ast.FindAll({param($n)
    $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -ceq 'Assert-UiResult'
},$true))
if ($defs.Count -ne 1) { throw 'Expected one production acceptance function.' }
. ([scriptblock]::Create($defs[0].Extent.Text))
# Independent expected inventory: do not derive expected IDs from function under test.
$ids = @(
    'MGUI-NATIVE-SHELL'
    'MGUI-NORMAL-FAIL-CLOSED'
    'MGUI-SECURITY-NEGATIVE'
    'MGUI-NAVIGATION'
    'MGUI-PREVIEW-ISOLATION'
    'MGUI-RESIZE-AND-ZOOM'
    'MGUI-OBSERVATION-READ-ONLY'
    'MGUI-SETUP-DRAFT-IPC'
    'MGUI-SETUP-FOLDER-PICKER'
    'MGUI-SHORTCUT-INDEPENDENT-READBACK'
)
function New-Report {
    [pscustomobject]@{status='PASS';results=@($ids | ForEach-Object {
        [pscustomobject]@{id=$_;status='PASS'}
    })}
}
$passed = 0
function Assert-Rejected([string]$Case,$Report) {
    $rejected = $false
    try { Assert-UiResult $Report } catch { $rejected = $true }
    if (!$rejected) { throw "Negative control accepted: $Case" }
    Write-Output "PASS $Case"
}
$valid = New-Report
Assert-UiResult $valid
Write-Output 'PASS all ten required results'
$passed++
foreach ($id in $ids) {
    $report = New-Report
    $report.results = @($report.results | Where-Object { $_.id -cne $id })
    Assert-Rejected "missing $id" $report
    $passed++
    $report = New-Report
    ($report.results | Where-Object { $_.id -ceq $id }).status = 'FAIL'
    Assert-Rejected "failed $id" $report
    $passed++
}
$report = New-Report
$report.results[7].id = $report.results[0].id
Assert-Rejected 'duplicate ID with expected count' $report
$passed++
$report = New-Report
$report.results[7].id = 'UNKNOWN'
Assert-Rejected 'unexpected ID with expected count' $report
$passed++
$report = New-Report
$report.status = 'FAIL'
Assert-Rejected 'report status FAIL despite all passing rows' $report
$passed++
$report = New-Report
$report.results[7].status = 'SKIP'
Assert-Rejected 'required setup result skipped' $report
$passed++
$report = New-Report
$report.results[7].status = 'pass'
Assert-Rejected 'noncanonical result status' $report
$passed++
$report = New-Report
$report.results += [pscustomobject]@{id='UNEXPECTED';status='PASS'}
Assert-Rejected 'extra result' $report
$passed++
Assert-Rejected 'null report' $null
$passed++
Write-Output "UI_RESULT_GATE_PASS=$passed"
