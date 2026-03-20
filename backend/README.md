# Backend

FastAPI backend for the Project Management MVP.

## Run locally (without Docker)

```bash
uv sync --group dev
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Part 3 note: the backend serves static frontend files from
`backend/static/frontend`. In Docker this is produced by the frontend build stage.

## API endpoints

- `GET /api/health` -> health status
- `GET /api/hello` -> sample response
- `GET /api/board?username=<name>` -> fetch board JSON for user
- `PUT /api/board?username=<name>` -> replace board JSON for user
- `POST /api/ai/smoke` -> hardcoded OpenRouter smoke prompt (`2+2`)
- `POST /api/ai/chat` -> AI chat with structured output and optional board update

`/api/board` uses SQLite and auto-creates `backend/data/pm.db` on startup.
If the DB is new, it seeds user `user` and one default board.

`/api/ai/chat` request shape:

```json
{
  "username": "user",
  "message": "Move one task to Done",
  "history": [
    { "role": "user", "content": "Earlier message" },
    { "role": "assistant", "content": "Earlier answer" }
  ]
}
```

## Test

```bash
uv run pytest
```
