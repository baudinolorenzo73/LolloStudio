@echo off
setlocal
cd /d "%~dp0source\LolloViewer" || goto fail
where dotnet >nul 2>nul || (
  echo Serve .NET SDK 8. Installa lo SDK e riprova.
  goto fail
)
echo [1/3] Ripristino librerie...
dotnet restore LolloViewer.csproj -r win-x64 --source https://api.nuget.org/v3/index.json || goto fail
echo [2/3] Controlli della copia e dei duplicati...
dotnet run --project ..\LolloViewer.Tests\LolloViewer.Tests.csproj || goto fail
echo [3/3] Compilazione versioni Windows x64...
dotnet publish LolloViewer.csproj -c Release -r win-x64 --self-contained false -p:PublishSingleFile=true -p:DebugType=none -o "%~dp0builds\LolloViewer-compatto" --source https://api.nuget.org/v3/index.json || goto fail
dotnet publish LolloViewer.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:EnableCompressionInSingleFile=true -p:DebugType=none -o "%~dp0builds\LolloViewer-autonomo" --source https://api.nuget.org/v3/index.json || goto fail
echo.
echo Fatto. Apri "%~dp0builds\LolloViewer-compatto" oppure "%~dp0builds\LolloViewer-autonomo".
if /i not "%~1"=="--no-pause" pause
exit /b 0
:fail
echo Compilazione interrotta. Leggi l'errore qui sopra.
if /i not "%~1"=="--no-pause" pause
exit /b 1
