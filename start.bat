@echo off
setlocal EnableDelayedExpansion

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"
set "PYTHON=%ROOT%\services\api\venv\Scripts\python.exe"

echo [start] Checking VidyAI prerequisites...

where docker >nul 2>&1 || (echo [error] Docker CLI is not installed. & exit /b 1)
where npm.cmd >nul 2>&1 || (echo [error] Node.js/npm is not installed. & exit /b 1)
if not exist "%PYTHON%" (
    echo [error] Missing API environment: services\api\venv
    echo         Run the provisioning commands in docs\local-development.md.
    exit /b 1
)
if not exist "%ROOT%\.env" (
    echo [error] Missing .env. Copy .env.example and add local Supabase keys.
    exit /b 1
)
if not exist "%ROOT%\apps\web\.env.local" (
    echo [error] Missing apps\web\.env.local.
    exit /b 1
)
if not exist "%ROOT%\apps\partner\.env.local" (
    echo [error] Missing apps\partner\.env.local.
    exit /b 1
)
if not exist "%ROOT%\apps\web\node_modules" (
    echo [error] Student dependencies are missing. Run npm.cmd ci in apps\web.
    exit /b 1
)
if not exist "%ROOT%\apps\partner\node_modules" (
    echo [error] Partner dependencies are missing. Run npm.cmd ci in apps\partner.
    exit /b 1
)

docker info >nul 2>&1 || (
    echo [error] Docker Desktop is not running.
    exit /b 1
)

echo [start] Starting local Supabase...
pushd "%ROOT%"
call npx.cmd --yes supabase start
if errorlevel 1 (popd & echo [error] Supabase failed to start. & exit /b 1)

echo [start] Starting Redis and RabbitMQ...
docker compose -f infra\docker-compose.yml up -d
if errorlevel 1 (popd & echo [error] Docker infrastructure failed to start. & exit /b 1)
popd

echo [start] Launching API, portals, worker, and scheduler...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\scripts\manage-local-processes.ps1" start
if errorlevel 1 (echo [error] Application processes failed to launch. & exit /b 1)

echo [start] Waiting for HTTP services...
set "API_UP="
set "WEB_UP="
set "PARTNER_UP="
for /L %%I in (1,1,45) do (
    curl.exe -fsS http://localhost:8000/health >nul 2>&1 && set "API_UP=1"
    curl.exe -fsS http://localhost:3000 >nul 2>&1 && set "WEB_UP=1"
    curl.exe -fsS http://localhost:3001 >nul 2>&1 && set "PARTNER_UP=1"
    if defined API_UP if defined WEB_UP if defined PARTNER_UP goto ready
    ping.exe -n 2 127.0.0.1 >nul
)

:ready
echo.
if defined API_UP (echo [ ok ] API             http://localhost:8000/docs) else echo [fail] API :8000
if defined WEB_UP (echo [ ok ] Student portal  http://localhost:3000) else echo [fail] Student :3000
if defined PARTNER_UP (echo [ ok ] Partner portal  http://localhost:3001) else echo [fail] Partner :3001
echo [info] Supabase Studio http://localhost:54423
echo [info] RabbitMQ UI     http://localhost:15672  ^(vidyai / vidyai_dev^)
echo [info] Use stop.bat to stop the complete local stack.
