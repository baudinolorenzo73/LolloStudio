param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = 'Stop'
if($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted'){
  throw 'Eseguire esclusivamente su un runner GitHub-hosted temporaneo.'
}

$Package = (Resolve-Path -LiteralPath $Package).Path
$installRoot = Join-Path $env:LOCALAPPDATA 'Programs\LolloStudio'
$screenData = Join-Path $env:LOCALAPPDATA 'ScreenAI'
$viewerData = Join-Path $env:APPDATA 'LolloViewer'
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
if((Test-Path $installRoot) -or (Test-Path $screenData) -or (Test-Path $viewerData)){
  throw 'Il profilo di test contiene già dati LolloStudio.'
}

function Assert-Equal($Actual, $Expected, [string]$Description){
  if($Actual -cne $Expected){throw "$Description (atteso: $Expected, rilevato: $Actual)"}
}

$installer = Join-Path $Package 'Install.ps1'
$expectedRun = '"' + (Join-Path $installRoot 'Modules\ScreenAI\ScreenAI.exe') + '" --startup'
& $installer -NoLaunch -NoDefaultApps
Assert-Equal (Get-ItemPropertyValue -LiteralPath $run -Name ScreenAI) $expectedRun 'Avvio predefinito'
Write-Host 'Installazione pulita superata.'

New-Item -ItemType Directory -Path $viewerData | Out-Null
$settings = Join-Path $screenData 'settings.json'
$fixtures = @{
  $settings = '{"StartWithWindows":false,"SaveHistory":true}'
  (Join-Path $screenData 'history.json') = '[{"Timestamp":"2026-01-01T10:00:00","Prompt":"test","Answer":"test","Model":"fake"}]'
  (Join-Path $viewerData 'settings.json') = '{"TestFixture":true}'
  (Join-Path $env:RUNNER_TEMP 'lollostudio-user-file.txt') = 'File utente fittizio'
}
$hashes = @{}
foreach($path in $fixtures.Keys){
  Set-Content -LiteralPath $path -Value $fixtures[$path] -Encoding UTF8
  $hashes[$path] = (Get-FileHash -LiteralPath $path).Hash
}
function Assert-FixturesPreserved {
  foreach($path in $hashes.Keys){
    Assert-Equal (Get-FileHash -LiteralPath $path).Hash $hashes[$path] "File conservato: $path"
  }
}

# Leave the startup value from the clean install in place to simulate a stale entry.
New-ItemProperty -LiteralPath $run -Name 'LolloStudioTestUnrelated' -Value 'test' -Force | Out-Null
foreach($attempt in 1..2){
  & $installer -NoLaunch -NoDefaultApps
  Assert-Equal ((Get-Item -LiteralPath $run).GetValueNames() -contains 'ScreenAI') $false "Voce residua rimossa al passaggio $attempt"
  Assert-Equal (Get-ItemPropertyValue -LiteralPath $run -Name 'LolloStudioTestUnrelated') 'test' 'Altra voce di avvio conservata'
  Assert-FixturesPreserved
}
Write-Host 'Aggiornamento con avvio disattivato e ripetizione superati.'

# Also verify uninstall removes an entry pointing at this installation.
New-ItemProperty -LiteralPath $run -Name ScreenAI -Value $expectedRun -Force | Out-Null
function Read-Host { 'SI' }
function Start-Process { param([string]$FilePath) Assert-Equal $FilePath 'ms-settings:defaultapps' 'Apertura impostazioni prevista' }
& (Join-Path $installRoot 'Uninstall.ps1')
Assert-Equal (Test-Path -LiteralPath $installRoot) $false 'Programmi disinstallati'
Assert-Equal ((Get-Item -LiteralPath $run).GetValueNames() -contains 'ScreenAI') $false 'Voce di avvio rimossa dalla disinstallazione'
Assert-Equal (Get-ItemPropertyValue -LiteralPath $run -Name 'LolloStudioTestUnrelated') 'test' 'Altra voce di avvio conservata'
Assert-FixturesPreserved
Write-Host 'Disinstallazione e conservazione dei dati superate.'
