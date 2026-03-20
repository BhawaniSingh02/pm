# Project Management MVP

Current MVP status includes:

- FastAPI backend in `backend/`
- Docker multi-stage build: frontend static export + backend serving
- Root path `/` served by backend using built frontend assets
- Start/stop scripts in `scripts/` for Windows/macOS/Linux

## Run with scripts

- Windows PowerShell: `./scripts/start-server.ps1`
- Windows CMD: `scripts\\start-server.bat`
- macOS/Linux: `bash ./scripts/start-server.sh`

Stop:

- Windows PowerShell: `./scripts/stop-server.ps1`
- Windows CMD: `scripts\\stop-server.bat`
- macOS/Linux: `bash ./scripts/stop-server.sh`
