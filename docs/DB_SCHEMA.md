# Part 5: Database Schema Proposal (SQLite + JSON Board)

## Goals

- Support multiple users in the database from day one.
- Keep MVP behavior simple: one board per signed-in user.
- Store full board state as JSON to minimize backend complexity.
- Keep schema stable for Parts 6-10.

## Proposed database file

- Path: `backend/data/pm.db`
- Engine: SQLite
- Creation: auto-create on backend startup if file is missing.

## Proposed schema

```sql
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
  updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

CREATE TABLE IF NOT EXISTS boards (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE,
  board_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
  updated_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_boards_user_id ON boards(user_id);
```

## Why this shape

- `users` supports future multi-user directly.
- `boards.user_id UNIQUE` enforces exactly one board per user at DB level.
- `board_json` stores entire Kanban in one row, which keeps read/write logic simple for MVP.
- Timestamps support debugging and future sync logic.

## Board JSON shape (stored in `boards.board_json`)

```json
{
  "columns": [
    { "id": "col-backlog", "title": "Backlog", "cardIds": ["card-1"] }
  ],
  "cards": {
    "card-1": { "id": "card-1", "title": "Example", "details": "Example details" }
  }
}
```

This matches the current frontend `BoardData` shape so no transformation layer is required for MVP.

## Seed data for MVP login

On first startup (if missing), backend inserts:

1. User:
   - `username`: `user`
   - `password_hash`: hash of `password` (not plain text in DB)
2. Board for that user:
   - `board_json`: current default board payload (same shape as frontend initial board)

## Initialization strategy

- Backend startup flow:
  1. Ensure `backend/data/` exists.
  2. Open/create SQLite DB file.
  3. Run `CREATE TABLE IF NOT EXISTS ...`.
  4. Ensure MVP user row exists.
  5. Ensure that user has exactly one board row.

- If tables already exist, startup is no-op for schema creation.

## Migration strategy (simple and explicit)

- Use `PRAGMA user_version` for schema versioning.
- Start at `user_version = 1` for this schema.
- Future migrations:
  - Check current version on startup.
  - Apply ordered SQL migration steps.
  - Increment `user_version`.

No external migration framework is required for MVP.

## Query patterns for Part 6

- Read board by username:
  - resolve `users.id` by username
  - `SELECT board_json FROM boards WHERE user_id = ?`

- Update board by username:
  - resolve `users.id` by username
  - `UPDATE boards SET board_json = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?`

## Constraints and tradeoffs

- JSON blob storage is simple and fast to implement, but not ideal for complex querying/reporting.
- Full-board writes are acceptable for MVP scale and local usage.
- Normalized card/column tables can be introduced later if needed.

## Validation checklist for Part 5 sign-off

- Multi-user capable schema present: yes.
- One board per user enforced at DB level: yes.
- JSON payload aligns with current frontend: yes.
- Auto-create DB strategy defined: yes.
- Migration/version strategy defined: yes.
