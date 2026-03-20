# Backend overview

## Stack

- FastAPI
- Uvicorn
- uv for dependency and task execution

## Current responsibilities

- Serve built frontend static export at `/` from `backend/static/frontend`
- Expose health endpoint at `/api/health`
- Expose sample API endpoint at `/api/hello`
- Expose board endpoints:
  - `GET /api/board?username=<name>`
  - `PUT /api/board?username=<name>`
- Initialize SQLite database on startup and seed MVP user/board if missing

## Key files

- `backend/app/main.py`: FastAPI app and routes
- `backend/app/db.py`: SQLite init + board read/write
- `backend/app/models.py`: board schema validation models
- `backend/tests/test_main.py`: tests for root/static + basic API
- `backend/tests/test_board_api.py`: tests for board CRUD + validation
- `backend/pyproject.toml`: Python dependencies and pytest coverage settings
