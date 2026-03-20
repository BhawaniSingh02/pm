# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A full-stack Project Management MVP: a Kanban board with AI chat sidebar. The frontend is a Next.js static export served by the Python backend.

## Development Commands

### Frontend (`cd frontend`)

```bash
npm install
npm run dev                  # Dev server (localhost:3000)
npm run build                # Static export to frontend/out/
npm run lint                 # ESLint
npm run test:unit            # Vitest unit tests (run once)
npm run test:unit:watch      # Vitest watch mode
npm run test:e2e             # Playwright E2E tests
npm run test:all             # Unit + E2E
```

Run a single unit test file:
```bash
npx vitest run src/lib/api.test.ts
```

### Backend (`cd backend`)

```bash
uv sync --group dev
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000   # Dev server
uv run pytest                  # All tests with coverage
uv run pytest tests/test_board_api.py   # Single test file
uv run pytest -k "test_name"   # Single test by name
```

### Docker (full stack)

```bash
# Windows PowerShell
.\scripts\start-server.ps1    # Build image + run container on :8000
.\scripts\stop-server.ps1     # Stop + remove container

# macOS/Linux
./scripts/start-server.sh
./scripts/stop-server.sh
```

## Architecture

### Data Flow

```
Browser → AuthGate (auth check) → LoginForm or KanbanBoard + AIChatSidebar
                                          ↓
                              src/lib/api.ts (fetch/save board)
                                          ↓
                              GET/PUT /api/board?username=...
                                          ↓
                              FastAPI → SQLite (backend/data/pm.db)
```

### Auth Model

Auth is **frontend-only and hardcoded** (`user`/`password` via `src/lib/auth.ts`). The backend does not validate credentials — it looks up boards by username string only. Auth state is persisted in `localStorage` (`pm-authenticated`, `pm-username`).

### Board Data Model

```typescript
// src/lib/kanban.ts
interface Card { id: string; title: string; details: string }
interface Column { id: string; title: string; cardIds: string[] }
interface BoardData { columns: Column[]; cards: Record<string, Card> }
```

Columns contain ordered `cardIds`; cards are stored in a flat map. `moveCard()` in `src/lib/kanban.ts` handles all drag-drop state transitions.

### Backend API (`backend/app/main.py`)

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/api/board` | GET | Fetch board JSON (`?username=`) |
| `/api/board` | PUT | Save board JSON (`?username=`) |
| `/api/ai/chat` | POST | AI chat; optionally returns a `board_update` |
| `/api/health` | GET | Health check |
| `/` | GET | Serves static frontend from `backend/static/frontend/` |

### AI Chat (`backend/app/`)

- `ai_service.py`: Builds prompts (board state + history + message), parses structured JSON responses
- `openrouter.py`: HTTP client for OpenRouter API; reads `OPENROUTER_API_KEY` from env or `.env` file; tries primary model then fallback
- AI responses follow the schema: `{ "reply": string, "board_update": BoardData | null }`

### Database (`backend/app/db.py`)

SQLite at `backend/data/pm.db`. Two tables: `users` (id, username, password_hash) and `boards` (user_id UNIQUE, board_json TEXT). Seeded on first startup with `user`/`password` + a default board. Schema version tracked via `PRAGMA user_version`.

### Static Export

`frontend/next.config.ts` sets `output: "export"`. `npm run build` produces `frontend/out/`. The Dockerfile copies this to `backend/static/frontend/` where FastAPI serves it.

## Test Coverage Gates

Both frontend (Vitest) and backend (pytest) enforce **80% minimum coverage**. Tests will fail if coverage drops below this threshold.

## Key Constraints

- Next.js is configured for **static export only** — no server-side rendering or API routes in the frontend.
- Drag-and-drop uses `@dnd-kit` (core + sortable). Cards are sortable across columns.
- Tailwind v4 is used (PostCSS plugin, not the v3 config file approach).
- The `@` alias resolves to `frontend/src/` in both TypeScript and Vitest configs.
