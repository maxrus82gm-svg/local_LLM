@echo off
powershell.exe -NoProfile -File "%~dp0Create-DesktopShortcut.ps1"
if errorlevel 1 (
  echo Shortcut was not created. Review the error above.
  pause
  exit /b 1
)
