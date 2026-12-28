@echo off
setlocal
title Crea ZIP sorgenti ScreenAI - by Lollo
cd /d "%~dp0"

if not exist "%~dp0Crea-ZIP-Sorgenti-ScreenAI.ps1" (
  echo ERRORE: manca Crea-ZIP-Sorgenti-ScreenAI.ps1
  pause
  exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Crea-ZIP-Sorgenti-ScreenAI.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"

echo.
if not "%EXIT_CODE%"=="0" echo Operazione non completata.
pause
exit /b %EXIT_CODE%
