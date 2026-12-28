@echo off
setlocal
cd /d "%~dp0"
title LolloPhoto Optimizer - avvio Windows
where py >nul 2>nul
if errorlevel 1 (
  echo Python Launcher non trovato. Installa Python 3.11 o superiore da python.org
  echo Ricorda di abilitare Python Launcher e Add Python to PATH.
  pause
  exit /b 1
)
py -3 -c "import PIL; from PIL import features; assert 11 <= int(PIL.__version__.split('.')[0]) < 14 and features.check('webp')" >nul 2>nul
if errorlevel 1 (
  echo Installazione della libreria Pillow necessaria...
  py -3 -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Installazione fallita. Controlla la rete e Python.
    pause
    exit /b 1
  )
)
py -3 -m lollophoto
if errorlevel 1 (
  echo LolloPhoto ha segnalato un errore.
  pause
)
