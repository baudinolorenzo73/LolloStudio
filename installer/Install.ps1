param([switch]$NoLaunch,[switch]$NoDefaultApps)
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'Programs\LolloStudio'
$runKey = 'Software\Microsoft\Windows\CurrentVersion\Run'
$legacyRun = (Get-ItemProperty -LiteralPath "HKCU:\$runKey" -Name ScreenAI -ErrorAction SilentlyContinue).ScreenAI
$source = Join-Path $PSScriptRoot 'payload'
$required = @('LolloStudio.exe','Modules\ScreenAI\ScreenAI.exe','Modules\LolloViewer\LolloViewer.exe','Modules\LolloPhoto\LolloPhotoOptimizer.exe','Modules\LolloConvert\LolloConvert.exe')
foreach($file in $required){ if(!(Test-Path -LiteralPath (Join-Path $source $file))){throw "Pacchetto incompleto: $file"} }
if(Get-Process -Name ScreenAI,LolloViewer,LolloPhotoOptimizer,LolloConvert,LolloStudio -ErrorAction SilentlyContinue){throw 'Chiudi LolloStudio, ScreenAI (menu vicino all orologio > Esci), LolloViewer, LolloPhoto e LolloConvert prima di installare.'}
# Validate the previous configuration before replacing binaries.
$settingsFile = Join-Path $env:LOCALAPPDATA 'ScreenAI\settings.json'
New-Item -ItemType Directory -Path (Split-Path $settingsFile) -Force | Out-Null
if(Test-Path $settingsFile){
  $config = Get-Content -LiteralPath $settingsFile -Raw | ConvertFrom-Json
  if($null -eq $config){throw 'Configurazione ScreenAI non leggibile. Nessuna sovrascrittura.'}

}else{$config = [pscustomobject]@{}}
# Stage complete payload before replacing application binaries; no user data is in this folder.
$stage = "$root.installing"
if(Test-Path $stage){throw "Cartella di installazione temporanea gia presente: $stage. Verificare e rinominare manualmente."}
New-Item -ItemType Directory -Path $stage -Force | Out-Null
Copy-Item -Path (Join-Path $source '*') -Destination $stage -Recurse -Force
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Uninstall.ps1') -Destination $stage
$old = "$root.previous-$(Get-Date -Format yyyyMMdd-HHmmssfff)"
if(Test-Path $root){Move-Item -LiteralPath $root -Destination $old}
try { Move-Item -LiteralPath $stage -Destination $root } catch { if(Test-Path $old){Move-Item -LiteralPath $old -Destination $root}; throw }
$viewer = Join-Path $root 'Modules\LolloViewer\LolloViewer.exe'
$screen = Join-Path $root 'Modules\ScreenAI\ScreenAI.exe'
$launcher = Join-Path $root 'LolloStudio.exe'
$photo = Join-Path $root 'Modules\LolloPhoto\LolloPhotoOptimizer.exe'
$convert = Join-Path $root 'Modules\LolloConvert\LolloConvert.exe'
function Set-RegValue([string]$path,[string]$name,[string]$value){
  $key = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($path)
  try {$key.SetValue($name,$value,[Microsoft.Win32.RegistryValueKind]::String)} finally {$key.Close()}
}
$progId = 'LolloStudio.Image'
$base = 'Software\Classes\' + $progId
Set-RegValue $base '' 'Immagine LolloViewer'
Set-RegValue "$base\DefaultIcon" '' ('"' + $viewer + '",0')
Set-RegValue "$base\shell\open\command" '' ('"' + $viewer + '" "%1"')
Set-RegValue 'Software\Classes\Applications\LolloViewer.exe' 'FriendlyAppName' 'LolloViewer'
Set-RegValue 'Software\Classes\Applications\LolloViewer.exe\shell\open\command' '' ('"' + $viewer + '" "%1"')
$cap = 'Software\LolloStudio\LolloViewer\Capabilities'
Set-RegValue $cap 'ApplicationName' 'LolloViewer'
Set-RegValue $cap 'ApplicationDescription' 'Visualizzatore immagini LolloStudio'
Set-RegValue $cap 'ApplicationIcon' ('"' + $viewer + '",0')
$extensions = (Get-Content -LiteralPath (Join-Path $root 'formats.txt')) | Where-Object { $_ -match '^\.[a-z0-9]+$' }
foreach($ext in $extensions){
  Set-RegValue "$cap\FileAssociations" $ext $progId
  Set-RegValue "Software\Classes\$ext\OpenWithProgids" $progId ''
  Set-RegValue 'Software\Classes\Applications\LolloViewer.exe\SupportedTypes' $ext ''
}
Set-RegValue 'Software\RegisteredApplications' 'LolloViewer' $cap
# Migrate a local existing open.env if the old startup path is known. Never print keys.
$envFile = Join-Path (Split-Path $settingsFile) 'open.env'
if(!(Test-Path $envFile) -and $legacyRun -match '^"([^"]+\\ScreenAI\.exe)"'){
  $legacyExe = $Matches[1]
  $legacyEnv = Join-Path (Split-Path $legacyExe) 'open.env'
  # If upgrading a prior suite, it was moved to the backup installation directory.
  if(!(Test-Path $legacyEnv) -and $legacyExe.StartsWith($root + '\',[StringComparison]::OrdinalIgnoreCase) -and (Test-Path $old)){
    $legacyEnv = Join-Path $old 'Modules\ScreenAI\open.env'
  }
  if(Test-Path -LiteralPath $legacyEnv){
    Add-Type -AssemblyName System.Security
    $legacyText = [IO.File]::ReadAllText($legacyEnv)
    if (!$legacyText.StartsWith('SCREENAI-DPAPI-1:')) {
      $bytes = [Text.Encoding]::UTF8.GetBytes($legacyText)
      try {
        $encrypted = [Security.Cryptography.ProtectedData]::Protect($bytes, $null, [Security.Cryptography.DataProtectionScope]::CurrentUser)
        $legacyText = 'SCREENAI-DPAPI-1:' + [Convert]::ToBase64String($encrypted)
      } finally { [Array]::Clear($bytes, 0, $bytes.Length) }
    }
    [IO.File]::WriteAllText($envFile, $legacyText)
  }
}
if($config.StartWithWindows -ne $false){
  Set-RegValue $runKey 'ScreenAI' ('"' + $screen + '" --startup')
}else{
  $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey($runKey, $true)
  if($null -ne $key){
    try { $key.DeleteValue('ScreenAI', $false) } finally { $key.Close() }
  }
}
$shell = New-Object -ComObject WScript.Shell
$start = Join-Path ([Environment]::GetFolderPath('Programs')) 'LolloStudio'
New-Item -ItemType Directory -Path $start -Force | Out-Null
foreach($item in @(@{Name='LolloStudio';Exe=$launcher},@{Name='ScreenAI';Exe=$screen},@{Name='LolloViewer';Exe=$viewer},@{Name='LolloPhoto';Exe=$photo},@{Name='LolloConvert';Exe=$convert})){
  $lnk = $shell.CreateShortcut((Join-Path $start ($item.Name+'.lnk')))
  $lnk.TargetPath=$item.Exe; $lnk.WorkingDirectory=Split-Path $item.Exe; $lnk.Save()
}
$lnk=$shell.CreateShortcut((Join-Path $start 'Disinstalla LolloStudio.lnk'))
$lnk.TargetPath = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$lnk.Arguments = '-NoProfile -ExecutionPolicy RemoteSigned -File "' + (Join-Path $root 'Uninstall.ps1') + '"'; $lnk.Save()
Write-Host "Installato: $root"
Write-Host 'Avvio con Windows configurato secondo le preferenze di ScreenAI.'
Write-Host 'Scegli LolloViewer nelle App predefinite, per ciascun formato. Windows richiede la scelta esplicita.'
if(!$NoLaunch){
  Start-Process -FilePath $screen -ArgumentList '--startup' -WorkingDirectory (Split-Path $screen)
  Start-Process -FilePath $launcher -WorkingDirectory $root
}
if(!$NoDefaultApps){Start-Process 'ms-settings:defaultapps'}
