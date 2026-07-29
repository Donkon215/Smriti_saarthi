@echo off
setlocal

set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

echo [stop] Stopping application processes...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%ROOT%\scripts\manage-local-processes.ps1" stop

echo [stop] Stopping Supabase...
pushd "%ROOT%"
call npx.cmd --yes supabase stop >nul 2>&1

echo [stop] Stopping Redis and RabbitMQ...
docker compose -f infra\docker-compose.yml down >nul 2>&1
popd

echo [ ok ] VidyAI local stack stopped.
