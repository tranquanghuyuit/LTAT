@echo off
setlocal
cd /d "%~dp0..\.."
powershell -ExecutionPolicy Bypass -File experiments\paper-reproduction\status.ps1
pause
