@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0Install.ps1"
if errorlevel 1 echo Installazione non completata. Leggi il messaggio qui sopra.
pause
