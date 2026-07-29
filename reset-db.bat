@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

echo This deletes local Supabase data and reapplies migrations and seed files.
set /p "CONFIRM=Type RESET to continue: "
if /I not "%CONFIRM%"=="RESET" exit /b 1

pushd "%ROOT%"
call npx.cmd --yes supabase start
if errorlevel 1 (
    popd
    echo [error] Supabase failed to start.
    exit /b 1
)
call npx.cmd --yes supabase db reset
set "RESULT=%ERRORLEVEL%"
popd
exit /b %RESULT%
