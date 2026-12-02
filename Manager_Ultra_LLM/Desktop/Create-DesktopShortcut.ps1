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
$iconLocation = ((Resolve-Path -LiteralPath $icon).Path) + ',0'
$shell = New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $link) {
    $old = $shell.CreateShortcut($link)
    if ($old.TargetPath -ne $target -or $old.WorkingDirectory -ne $work -or $old.Arguments -or
        (($old.IconLocation -replace ',\s*0) {
        throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
    }
    Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
    return
}
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.Arguments = ''
$shortcut.WorkingDirectory = $work
$shortcut.Description = 'Нейрополис — локальное окно Manager'
$shortcut.IconLocation = $iconLocation
$shortcut.Save()
Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
,'') -ne ($iconLocation -replace ',\s*0) {
        throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
    }
    Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
    return
}
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.Arguments = ''
$shortcut.WorkingDirectory = $work
$shortcut.Description = 'Нейрополис — локальное окно Manager'
$shortcut.IconLocation = $iconLocation
$shortcut.Save()
Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
,'')) -or $old.IconLocation -notmatch ',\s*0) {
        throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
    }
    Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
    return
}
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.Arguments = ''
$shortcut.WorkingDirectory = $work
$shortcut.Description = 'Нейрополис — локальное окно Manager'
$shortcut.IconLocation = $iconLocation
$shortcut.Save()
Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
) {
        throw 'Ярлык уже существует и отличается. Удалите или переименуйте его вручную после проверки.'
    }
    Write-Output 'DESKTOP_SHORTCUT_ALREADY_VALID'
    return
}
$shortcut = $shell.CreateShortcut($link)
$shortcut.TargetPath = $target
$shortcut.Arguments = ''
$shortcut.WorkingDirectory = $work
$shortcut.Description = 'Нейрополис — локальное окно Manager'
$shortcut.IconLocation = $iconLocation
$shortcut.Save()
Write-Output ("DESKTOP_SHORTCUT_CREATED="+$link)
