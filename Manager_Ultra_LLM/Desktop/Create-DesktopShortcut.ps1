# Explicit user action only; no automatic installation or existing shortcut overwrite.
[CmdletBinding()]
param([string]$DestinationDirectory = [Environment]::GetFolderPath('DesktopDirectory'))
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$exe = Join-Path $PSScriptRoot 'NeuropolisManager.exe'
$icon = Join-Path $PSScriptRoot 'resources\app\neuropolis.ico'
if (-not (Test-Path -LiteralPath $exe -PathType Leaf) -or -not (Test-Path -LiteralPath $icon -PathType Leaf)) {
    throw 'Распакуйте полный комплект Neuropolis Manager. EXE или иконка отсутствуют.'
}
if (-not $DestinationDirectory -or -not (Test-Path -LiteralPath $DestinationDirectory -PathType Container)) {
    throw 'Папка рабочего стола не найдена.'
}
$desktop = (Resolve-Path -LiteralPath $DestinationDirectory).Path
$link = Join-Path $desktop 'Нейрополис Manager.lnk'
$target = (Resolve-Path -LiteralPath $exe).Path
$work = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$iconPath = (Resolve-Path -LiteralPath $icon).Path
$iconLocation = $iconPath + ',0'
$stage = 'WScript.Shell activation'
try {
    $shell = New-Object -ComObject WScript.Shell
    if (Test-Path -LiteralPath $link) {
        $stage = 'existing shortcut open'
        $old = $shell.CreateShortcut($link)
        $stage = 'existing shortcut property readback'
        $iconMatches = ($old.IconLocation -match ',\s*0$') -and
            (($old.IconLocation -replace ',\s*0$','') -eq $iconPath)
        if ($old.TargetPath -ne $target -or $old.WorkingDirectory -ne $work -or
            $old.Arguments -or -not $iconMatches) {
            throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
        }
        Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
        return
    }
    $stage = 'new shortcut CreateShortcut'
    $shortcut = $shell.CreateShortcut($link)
    $stage = 'TargetPath setter'
    $shortcut.TargetPath = $target
    # Fresh links have no arguments. Avoid a redundant empty-string COM setter.
    $stage = 'Arguments default readback'
    if ($shortcut.Arguments) { throw 'New shortcut unexpectedly contains arguments.' }
    $stage = 'WorkingDirectory setter'
    $shortcut.WorkingDirectory = $work
    $stage = 'Description setter'
    $shortcut.Description = 'Нейрополис — локальное окно Manager'
    $stage = 'IconLocation setter'
    $shortcut.IconLocation = $iconLocation
    $stage = 'Save'
    $shortcut.Save()
    Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
} catch {
    $hr = '{0:X8}' -f $_.Exception.HResult
    throw ("Shortcut stage '{0}' failed (PowerShell {1}; HRESULT 0x{2}): {3}" -f
        $stage,$PSVersionTable.PSVersion,$hr,$_.Exception.Message)
}
