@echo off
setlocal

set CONTAINER_NAME=pm-mvp-app

for /f %%i in ('docker ps -a --format "{{.Names}}" ^| findstr /x %CONTAINER_NAME%') do (
  echo Stopping and removing container: %CONTAINER_NAME%
  docker rm -f %CONTAINER_NAME% >nul
  goto :done
)

echo Container not found: %CONTAINER_NAME%

:done
