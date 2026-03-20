@echo off
setlocal

set IMAGE_NAME=pm-mvp
set CONTAINER_NAME=pm-mvp-app
set PORT=8000
set ENV_FILE=.env

echo Building Docker image: %IMAGE_NAME%
docker build -t %IMAGE_NAME% .
if errorlevel 1 exit /b 1

for /f %%i in ('docker ps -a --format "{{.Names}}" ^| findstr /x %CONTAINER_NAME%') do (
  echo Removing existing container: %CONTAINER_NAME%
  docker rm -f %CONTAINER_NAME% >nul
)

echo Starting container: %CONTAINER_NAME%
if exist %ENV_FILE% (
  echo Using environment file: %ENV_FILE%
  docker run -d --name %CONTAINER_NAME% --env-file %ENV_FILE% -p %PORT%:8000 %IMAGE_NAME% >nul
) else (
  echo No .env file found at project root. OPENROUTER_API_KEY may be missing.
  docker run -d --name %CONTAINER_NAME% -p %PORT%:8000 %IMAGE_NAME% >nul
)
if errorlevel 1 exit /b 1

echo Server is up at http://localhost:%PORT%
echo Try:
echo   http://localhost:%PORT%/
echo   http://localhost:%PORT%/api/hello
