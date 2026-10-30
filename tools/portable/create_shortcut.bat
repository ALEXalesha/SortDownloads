@echo off
rem Recreates the Start Menu shortcut for the app (works from any folder).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0create_shortcut.ps1"
pause
