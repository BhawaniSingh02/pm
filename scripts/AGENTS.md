# Scripts overview

This folder contains start and stop scripts for Windows, macOS, and Linux.

## Start scripts

- `start-server.ps1`
- `start-server.bat`
- `start-server.sh`

Behavior:

- build Docker image `pm-mvp`
- remove old container `pm-mvp-app` if present
- start container on `http://localhost:8000`

## Stop scripts

- `stop-server.ps1`
- `stop-server.bat`
- `stop-server.sh`

Behavior:

- stop and remove container `pm-mvp-app` if it exists
