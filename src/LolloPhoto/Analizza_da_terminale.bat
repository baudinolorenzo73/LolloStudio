@echo off
setlocal
cd /d "%~dp0"
if "%~1"=="" (
  echo Trascina una cartella sopra questo BAT oppure usa l'interfaccia.
  pause
  exit /b 1
)
py -3 -m lollophoto --analizza "%~1"
pause
