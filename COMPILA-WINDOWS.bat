@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Build.ps1"
if errorlevel 1 echo Compilazione non completata. Copia il messaggio di errore.
pause
