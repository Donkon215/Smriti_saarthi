param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("start", "stop")]
    [string]$Action
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$runtimeDir = Join-Path $root ".runtime"
$python = Join-Path $root "services\api\venv\Scripts\python.exe"

function Stop-TrackedProcesses {
    if (-not (Test-Path -LiteralPath $runtimeDir)) {
        return
    }

    foreach ($pidFile in Get-ChildItem -LiteralPath $runtimeDir -Filter "*.pid" -File) {
        $processId = [int](Get-Content -LiteralPath $pidFile.FullName -Raw)
        if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
            & taskkill.exe /PID $processId /T /F *> $null
        }
        Remove-Item -LiteralPath $pidFile.FullName -Force
    }
}

Stop-TrackedProcesses

if ($Action -eq "stop") {
    exit 0
}

New-Item -ItemType Directory -Path $runtimeDir -Force | Out-Null

$processes = @(
    @{
        Name = "api"
        Title = "VidyAI-API"
        WorkingDirectory = $root
        Command = "`"$python`" -m uvicorn services.api.main:app --host 0.0.0.0 --port 8000 --reload"
    },
    @{
        Name = "student"
        Title = "VidyAI-Student"
        WorkingDirectory = Join-Path $root "apps\web"
        Command = "npm.cmd run dev"
    },
    @{
        Name = "partner"
        Title = "VidyAI-Partner"
        WorkingDirectory = Join-Path $root "apps\partner"
        Command = "npm.cmd run dev"
    },
    @{
        Name = "worker"
        Title = "VidyAI-Worker"
        WorkingDirectory = $root
        Command = "`"$python`" -m celery -A services.api.workers.celery_app:celery_app worker --loglevel=info --pool=solo"
    },
    @{
        Name = "beat"
        Title = "VidyAI-Beat"
        WorkingDirectory = $root
        Command = "`"$python`" -m celery -A services.api.workers.celery_app:celery_app beat --loglevel=info --schedule=.runtime/celerybeat-schedule"
    }
)

foreach ($definition in $processes) {
    $commandLine = "title $($definition.Title) && $($definition.Command)"
    $process = Start-Process `
        -FilePath $env:ComSpec `
        -ArgumentList @("/k", $commandLine) `
        -WorkingDirectory $definition.WorkingDirectory `
        -WindowStyle Minimized `
        -PassThru

    Set-Content `
        -LiteralPath (Join-Path $runtimeDir "$($definition.Name).pid") `
        -Value $process.Id `
        -NoNewline
}
