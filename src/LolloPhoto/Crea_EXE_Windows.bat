@echo off
setlocal
cd /d "%~dp0"
title LolloPhoto Optimizer - compila EXE Windows
where py >nul 2>nul
if errorlevel 1 (
 echo Python Launcher mancante. Installa Python 3.11 o superiore da python.org.
 pause
 exit /b 1
)
py -3 -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
 echo Dipendenze non installate.
 pause
 exit /b 1
)
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name LolloPhotoOptimizer --paths . --hidden-import=PIL._webp LolloPhoto_Start.py
if errorlevel 1 (
 echo Compilazione fallita: copia qui il testo di errore.
 pause
 exit /b 1
)
echo.
echo EXE generato: dist\LolloPhotoOptimizer.exe
echo Nessuna foto originale viene modificata.
pause
