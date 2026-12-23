@echo off

REM Setup script for Windows systems
REM This script sets up UV authentication and installs dependencies

echo Setting up UV authentication...
set UV_INDEX_GEN_AI_INTERNAL_USERNAME=oauth2accesstoken
for /f "delims=" %%i in ('gcloud auth print-access-token') do set UV_INDEX_GEN_AI_INTERNAL_PASSWORD=%%i
if "%UV_INDEX_GEN_AI_INTERNAL_PASSWORD%"=="" (
    echo Failed to get a gcloud access token. Run gcloud auth login and retry.
    exit /b 1
)

echo Installing dependencies via UV...
uv lock
if errorlevel 1 exit /b 1
uv sync
if errorlevel 1 exit /b 1

echo Setup completed successfully!
