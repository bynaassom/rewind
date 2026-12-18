@echo off
powershell.exe -NoProfile -STA -File "%~dp0Console.ps1"
if errorlevel 1 pause
