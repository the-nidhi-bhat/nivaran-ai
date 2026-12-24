@echo off
powershell.exe -NoProfile -STA -File "%~dp0scripts\Show-DemoAccess.ps1"
if errorlevel 1 pause
