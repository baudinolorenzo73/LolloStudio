param(
    [Parameter(Position = 0)]
    [string]$SourcePath
)

$ErrorActionPreference = 'Stop'

function Select-SourceFolder {
    Add-Type -AssemblyName System.Windows.Forms
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Seleziona la cartella completa del progetto ScreenAI'
    $dialog.ShowNewFolderButton = $false
    if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) {
        return $null
    }
    return $dialog.SelectedPath
}

try {
    Write-Host ''
    Write-Host 'CREA ZIP SORGENTI SCREENAI - by Lollo' -ForegroundColor Cyan
    Write-Host 'Esclude programmi compilati, cache, build e chiavi API.'
    Write-Host ''

    if ([string]::IsNullOrWhiteSpace($SourcePath)) {
        $SourcePath = Select-SourceFolder
        if ([string]::IsNullOrWhiteSpace($SourcePath)) {
            Write-Host 'Operazione annullata.' -ForegroundColor Yellow
            exit 2
        }
    }

    $source = (Resolve-Path -LiteralPath $SourcePath).Path.TrimEnd('\', '/')
    if (-not (Test-Path -LiteralPath $source -PathType Container)) {
        throw "La cartella non esiste: $SourcePath"
    }

    $projectName = Split-Path -Leaf $source
    if ([string]::IsNullOrWhiteSpace($projectName)) {
        throw 'Non selezionare la radice di un disco.'
    }

    $excludedDirectories = @(
        '.git', '.vs', '.idea', '.vscode',
        'bin', 'obj', 'publish', 'dist', 'build',
        'node_modules', 'packages', '.gradle',
        'TestResults', 'coverage', '.cache',
        '__pycache__', '.pytest_cache', '.venv', 'venv'
    )

    $excludedExtensions = @(
        '.exe', '.dll', '.pdb', '.msi', '.msix',
        '.apk', '.aab', '.class', '.jar', '.pyc',
        '.zip', '.7z', '.rar', '.log', '.tmp', '.bak',
        '.user', '.suo'
    )

    $excludedNames = @(
        'open.env', '.env', 'secrets.json'
    )

    $parent = Split-Path -Parent $source
    $timestamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $zipPath = Join-Path $parent ("{0}-sorgenti-{1}.zip" -f $projectName, $timestamp)
    $workRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("ScreenAI-ZIP-" + [guid]::NewGuid().ToString('N'))
    $stagedProject = Join-Path $workRoot $projectName
    New-Item -ItemType Directory -Path $stagedProject -Force | Out-Null

    Write-Host "Cartella: $source"
    Write-Host 'Raccolta dei file utili...'

    $copied = 0
    $skipped = 0
    $sourcePrefix = $source + [System.IO.Path]::DirectorySeparatorChar

    Get-ChildItem -LiteralPath $source -File -Recurse -Force | ForEach-Object {
        $file = $_
        $relative = $file.FullName.Substring($sourcePrefix.Length)
        $parts = $relative -split '[\\/]'
        $directoryParts = if ($parts.Count -gt 1) { $parts[0..($parts.Count - 2)] } else { @() }

        $skipDirectory = $false
        foreach ($part in $directoryParts) {
            if ($excludedDirectories -icontains $part) {
                $skipDirectory = $true
                break
            }
        }

        $skipFile = $skipDirectory -or
                    ($excludedExtensions -icontains $file.Extension) -or
                    ($excludedNames -icontains $file.Name)

        if ($skipFile) {
            $skipped++
            return
        }

        $destination = Join-Path $stagedProject $relative
        $destinationDirectory = Split-Path -Parent $destination
        New-Item -ItemType Directory -Path $destinationDirectory -Force | Out-Null
        Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
        $copied++
    }

    if ($copied -eq 0) {
        throw 'Nessun file utile trovato nella cartella selezionata.'
    }

    Compress-Archive -LiteralPath $stagedProject -DestinationPath $zipPath -CompressionLevel Optimal
    $zipSizeMb = [math]::Round((Get-Item -LiteralPath $zipPath).Length / 1MB, 2)

    Write-Host ''
    Write-Host 'ZIP CREATO CORRETTAMENTE' -ForegroundColor Green
    Write-Host "File inclusi: $copied"
    Write-Host "File esclusi: $skipped"
    Write-Host "Dimensione: $zipSizeMb MB"
    Write-Host "Risultato: $zipPath" -ForegroundColor Cyan

    Start-Process explorer.exe -ArgumentList "/select,`"$zipPath`""
}
catch {
    Write-Host ''
    Write-Host ('ERRORE: ' + $_.Exception.Message) -ForegroundColor Red
    exit 1
}
finally {
    if ($workRoot -and (Test-Path -LiteralPath $workRoot)) {
        Remove-Item -LiteralPath $workRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
