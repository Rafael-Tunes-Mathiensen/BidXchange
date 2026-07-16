[CmdletBinding()]
param(
    [switch]$SkipEditor,
    [switch]$SkipTests,
    [switch]$CreateSuperuser,
    [switch]$SkipGraphify
)

# Preparacao de desenvolvimento do BidXchange para Windows 10/11.
# Pode ser executado pelo setup-dev.cmd (duplo clique) ou diretamente no PowerShell.

$ErrorActionPreference = "Stop"
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$VenvPath = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"

function Write-Step([string]$Message) {
    Write-Host "`n==> $Message" -ForegroundColor Cyan
}

function Invoke-External([string]$FilePath, [string[]]$Arguments) {
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "O comando falhou (codigo $LASTEXITCODE): $FilePath $($Arguments -join ' ')"
    }
}

function Find-SupportedPython {
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python314\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python313\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Python\pythoncore-3.14-64\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Python\pythoncore-3.13-64\python.exe"),
        (Join-Path $env:LOCALAPPDATA "Python\pythoncore-3.12-64\python.exe"),
        (Join-Path $env:ProgramFiles "Python314\python.exe"),
        (Join-Path $env:ProgramFiles "Python313\python.exe"),
        (Join-Path $env:ProgramFiles "Python312\python.exe")
    )

    $pythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($pythonCommand -and $pythonCommand.Source -notlike "*WindowsApps*") {
        $candidates += $pythonCommand.Source
    }

    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        if (-not (Test-Path $candidate)) {
            continue
        }

        try {
            $version = (& $candidate -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')").Trim()
            if ($LASTEXITCODE -eq 0 -and $version -in @("3.12", "3.13", "3.14")) {
                return $candidate
            }
        }
        catch {
            # Tenta o proximo executavel encontrado.
        }
    }

    $launcher = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($launcher) {
        foreach ($requestedVersion in @("3.14", "3.13", "3.12")) {
            try {
                $candidate = (& $launcher.Source "-$requestedVersion" -c "import sys; print(sys.executable)").Trim()
                if ($LASTEXITCODE -eq 0 -and (Test-Path $candidate)) {
                    return $candidate
                }
            }
            catch {
                # Essa versao nao esta registrada no Python Launcher.
            }
        }
    }

    return $null
}

function Install-WingetPackage([string]$Id, [string]$Name) {
    $winget = Get-Command winget.exe -ErrorAction SilentlyContinue
    if (-not $winget) {
        throw "O Windows Package Manager (winget) nao foi encontrado. Instale/atualize o App Installer pela Microsoft Store e execute este arquivo novamente."
    }

    Write-Step "Instalando $Name"
    Invoke-External $winget.Source @(
        "install", "--id", $Id, "--exact", "--source", "winget",
        "--accept-package-agreements", "--accept-source-agreements", "--silent"
    )
}

function Find-CodeEditor {
    $codeCommand = Get-Command code.cmd -ErrorAction SilentlyContinue
    if ($codeCommand) {
        return $codeCommand.Source
    }

    $locations = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Microsoft VS Code\Code.exe"),
        (Join-Path $env:ProgramFiles "Microsoft VS Code\Code.exe")
    )
    foreach ($location in $locations) {
        if (Test-Path $location) {
            return $location
        }
    }

    return $null
}

function Find-DockerDesktop {
    $locations = @(
        (Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"),
        (Join-Path $env:LOCALAPPDATA "Docker\Docker Desktop.exe")
    )
    foreach ($location in $locations) {
        if (Test-Path $location) {
            return $location
        }
    }

    return $null
}

function Test-DockerEngine([string]$Docker) {
    & $Docker info *> $null
    return $LASTEXITCODE -eq 0
}

try {
    Write-Host "BidXchange - preparacao do ambiente de desenvolvimento" -ForegroundColor Green
    Write-Host "Pasta do projeto: $ProjectRoot"

    if (-not (Test-Path (Join-Path $ProjectRoot "manage.py")) -or
        -not (Test-Path (Join-Path $ProjectRoot "requirements\development.txt"))) {
        throw "Execute este arquivo a partir de um clone completo do repositorio BidXchange."
    }

    Write-Step "Verificando Python"
    $Python = Find-SupportedPython
    if (-not $Python) {
        Install-WingetPackage "Python.Python.3.14" "Python 3.14"
        for ($attempt = 1; $attempt -le 10 -and -not $Python; $attempt++) {
            Start-Sleep -Seconds 1
            $Python = Find-SupportedPython
        }
    }
    if (-not $Python) {
        throw "O Python foi instalado, mas ainda nao ficou disponivel nesta sessao. Feche esta janela e execute setup-dev.cmd novamente."
    }
    Invoke-External $Python @("--version")

    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) {
        Install-WingetPackage "Git.Git" "Git"
    }

    if (-not $SkipEditor) {
        $Editor = Find-CodeEditor
        if (-not $Editor) {
            Install-WingetPackage "Microsoft.VisualStudioCode" "Visual Studio Code"
            $Editor = Find-CodeEditor
        }
    }

    Write-Step "Verificando Docker Desktop e PostgreSQL"
    $DockerCommand = Get-Command docker.exe -ErrorAction SilentlyContinue
    if (-not $DockerCommand) {
        Install-WingetPackage "Docker.DockerDesktop" "Docker Desktop"
        $DockerCommand = Get-Command docker.exe -ErrorAction SilentlyContinue
    }
    if (-not $DockerCommand) {
        throw "O Docker Desktop foi instalado, mas o terminal precisa ser reiniciado. Execute setup-dev.cmd novamente."
    }

    $Docker = $DockerCommand.Source
    if (-not (Test-DockerEngine $Docker)) {
        $DockerDesktop = Find-DockerDesktop
        if (-not $DockerDesktop) {
            throw "O Docker foi encontrado, mas o Docker Desktop nao foi localizado."
        }

        Start-Process -FilePath $DockerDesktop -WindowStyle Hidden
        for ($attempt = 1; $attempt -le 90; $attempt++) {
            Start-Sleep -Seconds 1
            if (Test-DockerEngine $Docker) {
                break
            }
        }
    }
    if (-not (Test-DockerEngine $Docker)) {
        throw "O Docker Desktop nao iniciou. Abra-o, conclua a configuracao do WSL 2 e execute novamente."
    }

    Write-Step "Criando o ambiente virtual"
    if (-not (Test-Path $VenvPython)) {
        Invoke-External $Python @("-m", "venv", $VenvPath)
    }

    Write-Step "Instalando dependencias do projeto"
    Invoke-External $VenvPython @("-m", "pip", "install", "--upgrade", "pip")
    Invoke-External $VenvPython @("-m", "pip", "install", "-r", "requirements\development.txt")

    if (-not $SkipGraphify) {
        Write-Step "Integrando Graphify com o Codex"
        Invoke-External $VenvPython @("-m", "pip", "install", "-r", "requirements\graphify.txt")
        Invoke-External $VenvPython @("-m", "graphify", "install", "--platform", "codex")
    }

    $envFile = Join-Path $ProjectRoot ".env"
    if (-not (Test-Path $envFile)) {
        Write-Step "Criando configuracao local (.env)"
        Copy-Item (Join-Path $ProjectRoot ".env.example") $envFile
    }

    Write-Step "Preparando banco de dados local"
    Push-Location $ProjectRoot
    try {
        Invoke-External $Docker @("compose", "up", "-d", "--wait", "database")
        Invoke-External $VenvPython @("manage.py", "migrate")

        Write-Step "Verificando o projeto"
        Invoke-External $VenvPython @("manage.py", "check")
        Invoke-External $VenvPython @("-m", "ruff", "check", ".")
        Invoke-External $VenvPython @("-m", "ruff", "format", "--check", ".")

        if (-not $SkipTests) {
            Write-Step "Executando testes"
            Invoke-External $VenvPython @("manage.py", "test")
        }

        if ($CreateSuperuser) {
            Write-Step "Criando usuario administrador"
            Invoke-External $VenvPython @("manage.py", "createsuperuser")
        }
    }
    finally {
        Pop-Location
    }

    Write-Host "`nAmbiente pronto para desenvolvimento." -ForegroundColor Green
    Write-Host "Servidor local: .\.venv\Scripts\python.exe manage.py runserver"
    Write-Host "Administrador opcional: .\.venv\Scripts\python.exe manage.py createsuperuser"
    if (-not $SkipGraphify) {
        Write-Host "Graphify: no Codex, execute /graphify . para criar ou atualizar o mapa local do projeto"
    }

    if (-not $SkipEditor -and $Editor) {
        Write-Step "Abrindo o projeto no Visual Studio Code"
        Start-Process -FilePath $Editor -ArgumentList $ProjectRoot
    }
    elseif (-not $SkipEditor) {
        Write-Warning "O VS Code foi instalado, mas nao foi localizado nesta sessao. Abra-o manualmente e selecione: $ProjectRoot"
    }
}
catch {
    Write-Host "`nERRO: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
