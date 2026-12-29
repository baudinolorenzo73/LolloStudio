param([switch]$SkipTests)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Invoke-Checked([string]$exe,[string[]]$arguments) {
  & $exe @arguments
  if($LASTEXITCODE -ne 0){throw "$exe non riuscito (codice $LASTEXITCODE)"}
}
if(!(Get-Command dotnet -ErrorAction SilentlyContinue)){throw 'Installa .NET SDK 8 x64: https://dotnet.microsoft.com/download/dotnet/8.0'}
if(!(Get-Command py -ErrorAction SilentlyContinue)){throw 'Installa Python 3.15 x64 con Python Launcher: https://www.python.org/downloads/windows/'}
$out=Join-Path $PSScriptRoot 'builds\LolloStudio-Windows-x64'
$payload=Join-Path $out 'payload'
# Stage a new build, never overwrite a prior distribution until explicitly moved.
if(Test-Path $out){$out += '-'+(Get-Date -Format yyyyMMdd-HHmmssfff);$payload=Join-Path $out 'payload'}
New-Item -ItemType Directory -Path $payload -Force | Out-Null
$screen='src/Screen_AI/src/ScreenAI/ScreenAI.csproj'
$viewer='src/LolloViewer/source/LolloViewer/LolloViewer.csproj'
$launcher='src/Launcher/LolloStudio.csproj'
$photo=Join-Path $PSScriptRoot 'src\LolloPhoto'
$convert=Join-Path $PSScriptRoot 'src\LolloConvert'
$venv=Join-Path $PSScriptRoot '.build-venv'
# Python isolation. No global pip changes.
Invoke-Checked 'py' @('-3.15','-m','venv',$venv)
$python=Join-Path $venv 'Scripts\python.exe'
Invoke-Checked $python @('-m','pip','install','-r',(Join-Path $photo 'requirements.txt'),'-r',(Join-Path $convert 'requirements.txt'),'pytest==9.2.0')
if(!$SkipTests){
  Invoke-Checked 'dotnet' @('run','--project','src/LolloViewer/source/LolloViewer.Tests/LolloViewer.Tests.csproj','-c','Release')
  Invoke-Checked 'dotnet' @('run','--project','src/Screen_AI/tests/ScreenAI.CoreTests.csproj','-c','Release')
  Push-Location $photo
  try { Invoke-Checked $python @('-m','pytest','-q') } finally { Pop-Location }
  Push-Location $convert
  try { Invoke-Checked $python @('-m','unittest','-v','test_converter') } finally { Pop-Location }
}
foreach($item in @(@{Project=$screen;Dest='Modules\ScreenAI'},@{Project=$viewer;Dest='Modules\LolloViewer'},@{Project=$launcher;Dest=''})){
  $dest=if($item.Dest){Join-Path $payload $item.Dest}else{$payload}
  Invoke-Checked 'dotnet' @('publish',$item.Project,'-c','Release','-r','win-x64','--self-contained','true','-p:PublishSingleFile=true','-p:IncludeNativeLibrariesForSelfExtract=true','-p:EnableCompressionInSingleFile=true','-p:DebugType=none','-o',$dest)
}
$photoIcon=Join-Path $PSScriptRoot 'assets\lollophoto.ico'
$photoDist=Join-Path $payload 'Modules\LolloPhoto'
Push-Location $photo
try {Invoke-Checked $python @('-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed','--name','LolloPhotoOptimizer','--icon',$photoIcon,'--add-data',($photoIcon+';assets'),'--paths','.','--hidden-import','PIL._webp','--distpath',$photoDist,'LolloPhoto_Start.py')} finally {Pop-Location}
$convertIcon=Join-Path $PSScriptRoot 'assets\lolloconvert.ico'
$convertLogo=Join-Path $PSScriptRoot 'assets\marchio-lollo.png'
$convertDist=Join-Path $payload 'Modules\LolloConvert'
Push-Location $convert
try {
  Invoke-Checked $python @('-m','PyInstaller','--noconfirm','--clean','--onefile','--windowed',
    '--name','LolloConvert','--icon',$convertIcon,'--add-data',($convertIcon+';assets'),
    '--add-data',($convertLogo+';assets'),'--collect-data','reportlab','--distpath',$convertDist,'app.py')
} finally { Pop-Location }
Copy-Item 'installer\*' -Destination $out
Copy-Item 'formats.txt' -Destination $payload
Copy-Item 'README.md','CHANGELOG.md' -Destination $out
foreach($file in @('LolloStudio.exe','Modules\ScreenAI\ScreenAI.exe','Modules\LolloViewer\LolloViewer.exe','Modules\LolloPhoto\LolloPhotoOptimizer.exe','Modules\LolloConvert\LolloConvert.exe')){if(!(Test-Path (Join-Path $payload $file))){throw "EXE mancante: $file"}}
Write-Host "Pacchetto generato: $out"
Compress-Archive -Path (Join-Path $out '*') -DestinationPath "$out.zip"
Write-Host "ZIP installabile: $out.zip"

$setup = "$out-setup"
Invoke-Checked 'dotnet' @('publish','src/Setup/Setup.csproj','-c','Release','-r','win-x64','--self-contained','true','-p:PublishSingleFile=true','-p:IncludeNativeLibrariesForSelfExtract=true','-p:EnableCompressionInSingleFile=true','-p:DebugType=none',"-p:InstallerPayload=$out.zip",'-o',$setup)
Write-Host "Installer unico: $setup\LolloStudio-Setup.exe"
