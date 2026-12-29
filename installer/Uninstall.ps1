$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'Programs\LolloStudio'
if((Read-Host 'Eliminare i programmi LolloStudio? Le foto e le configurazioni rimangono. Scrivi SI') -ne 'SI'){return}
if(Get-Process -Name ScreenAI,LolloViewer,LolloPhotoOptimizer,LolloConvert,LolloStudio -ErrorAction SilentlyContinue){throw 'Prima chiudi i moduli LolloStudio.'}
$run='HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$value=(Get-ItemProperty -Path $run -Name ScreenAI -ErrorAction SilentlyContinue).ScreenAI
if($value -and $value.Contains((Join-Path $root 'Modules\ScreenAI\ScreenAI.exe'))){Remove-ItemProperty -Path $run -Name ScreenAI -ErrorAction SilentlyContinue}
Remove-ItemProperty 'HKCU:\Software\RegisteredApplications' -Name LolloViewer -ErrorAction SilentlyContinue
$formats=Join-Path $root 'formats.txt'
if(Test-Path $formats){foreach($ext in Get-Content $formats){if($ext -match '^\.[a-z0-9]+$'){Remove-ItemProperty "HKCU:\Software\Classes\$ext\OpenWithProgids" -Name LolloStudio.Image -ErrorAction SilentlyContinue}}}
foreach($entry in @('HKCU:\Software\Classes\LolloStudio.Image','HKCU:\Software\Classes\Applications\LolloViewer.exe','HKCU:\Software\LolloStudio\LolloViewer')){if(Test-Path $entry){Remove-Item $entry -Recurse -Force}}
$shortcuts=Join-Path ([Environment]::GetFolderPath('Programs')) 'LolloStudio'
if(Test-Path $shortcuts){Remove-Item $shortcuts -Recurse -Force}
if(Test-Path $root){Remove-Item -LiteralPath $root -Recurse -Force}
Write-Host 'Disinstallato. Foto, cronologia e configurazioni preservate. Scegli un nuovo visualizzatore in App predefinite.'
Start-Process 'ms-settings:defaultapps'
