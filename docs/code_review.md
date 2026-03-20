# Code Review

## Overview

| Layer | Stack | Lines | Tests |
|-------|-------|-------|-------|
| Backend | FastAPI, SQLite, httpx | ~630 | 29 tests |
| Frontend | Next.js, React, @dnd-kit | ~1,500 | Vitest + Playwright |
| Docker | Multi-stage build | 25 | Manual |

Overall the codebase is well-structured, readable, and testable. Issues are scoped to a few specific bugs and a small number of improvements.

---

## Backend

### Strengths

- **Pydantic v2 validation** with field constraints on all inputs (models.py).
- **bcrypt password hashing** with timing-safe comparison (db.py:74).
- **Atomic upsert** for board saves eliminates TOCTOU races (db.py:180).
- **Sanitized error messages** - server logs full detail, clients get generic messages (main.py:124).
- **AI safety guard** - rejects board updates that delete more than 50% of cards (main.py:39).
- **Rate limiting** on AI endpoints per client IP (main.py:28).
- **Factory pattern** (`create_app`) enables isolated test instances.

### Bugs

#### B1: `.env` file not found in Docker container

**File:** `backend/app/openrouter.py:31`

```python
env_path = Path(__file__).resolve().parents[2] / ".env"
```

This resolves to the host project root at runtime, not the container working directory. The Dockerfile does not copy `.env` into the image, so `_read_env_value` returns `None` and AI calls fail with `502 OPENROUTER_API_KEY is not configured.`

**Fix:** Either copy `.env` into the image, or set `OPENROUTER_API_KEY` as a Docker build ARG / environment variable at startup.

---

#### B2: `OPENROUTER_MODEL` global always points to paid fallback

**File:** `backend/app/openrouter.py:14`

```python
OPENROUTER_MODEL = FALLBACK_MODEL  # "openai/gpt-oss-120b"
```

`OPENROUTER_MODEL` is exported and returned by `/api/ai/smoke`. The variable is only assigned once at module load and never updated when the primary free model is used successfully. The smoke endpoint leaks which model class is configured.

**Fix:** Either return the model that was actually used, or accept this as informational-only.

---

#### B3: Rate limiter state is per-worker

**File:** `backend/app/main.py:25`

```python
_rate_store: dict[str, list[float]] = defaultdict(list)
```

The module-level `_rate_store` is process-local. If the backend runs with multiple uvicorn workers, each worker maintains its own counter and clients effectively get `n * 10` requests per window. This is acceptable for a single-worker MVP but should be documented.

---

### Minor Issues

#### MI1: Missing index on `users.username`

**File:** `backend/app/db.py:98-118`

The `boards.user_id` column has an index, but lookups in `get_board_for_user` and `update_board_for_user` join on `users.username` which has no index. For a single-user MVP this is irrelevant, but for multi-user at scale this will be a hotspot.

---

#### MI2: New SQLite connection per request

**File:** `backend/app/db.py:78,150,171`

Each `get_board_for_user` and `update_board_for_user` call opens and closes a fresh connection. This is correct for SQLite (no connection sharing issues) but adds overhead. Acceptable for MVP.

---

## Frontend

### Strengths

- **Clean component separation** - `AuthGate` handles orchestration, `KanbanBoard` owns local state, `KanbanColumn`/`KanbanCard` handle rendering.
- **Out-of-order save handling** using `latestSaveIdRef` (AuthGate.tsx:93) prevents stale responses from reverting board state.
- **Proper use of hooks** - `useMemo`, `useRef`, `useEffect` with correct dependency arrays.
- **Accessible UI** - `aria-label`, `role="alert"` on errors, keyboard-friendly.
- **TypeScript typing** throughout with no `any` leaks.

### Bugs

#### B4: Stale chat history passed to AI

**File:** `frontend/src/components/AuthGate.tsx:132-137`

```typescript
setChatMessages((prev) => [...prev, userMessage]);
// ...
const result = await sendAIChat(username, message, chatMessages);  // stale!
```

`chatMessages` in the closure is the state value from the previous render. The newly added `userMessage` is not included in the history sent to the backend. The first AI turn works, but every subsequent turn omits the most recent user message.

**Fix:** Capture the updated history in a variable:

```typescript
setChatMessages((prev) => {
  const next = [...prev, userMessage];
  sendAIChat(username, message, next).then(...);
  return next;
});
```

---

### Minor Issues

#### MI3: `initialData` imported but unused

**File:** `frontend/src/components/KanbanBoard.tsx:17`

```typescript
import { createId, initialData, moveCard, type BoardData } from "@/lib/kanban";
```

`initialData` is not referenced directly; it is only used as the default in `useState`. Either remove the import or use it explicitly.

---

#### MI4: `AuthGate` is large (215 lines)

The component manages auth state, board loading, board saving, chat state, AI interactions, and error states. Consider extracting:

- A custom hook for board load/save with the out-of-order handling
- A custom hook for chat state

This would improve testability and readability without changing behavior.

---

#### MI5: No spinner for save state

**File:** `frontend/src/components/KanbanBoard.tsx:183-186`

```tsx
{isSaving ? (
  <span className="...">Saving</span>
) : null}
```

The text "Saving" has no animated indicator. A CSS spinner would provide better feedback during slower network requests.

---

## Security

| Concern | Status | Notes |
|---------|--------|-------|
| Client-side auth | MVP accepted | localStorage is trivially spoofed |
| CSRF | Not protected | CORS allows localhost only; acceptable for local MVP |
| Error message sanitization | Fixed (M7) | Backend logs detail; client gets generic messages |
| Password storage | Fixed (H1) | bcrypt with gensalt |
| AI board safety | Fixed (H5) | >50% card deletion rejected |
| Input field limits | Fixed (M5) | max_length enforced via Pydantic and HTML attributes |

The security posture is appropriate for the stated MVP scope. Production would require server-side session validation, CSRF tokens, and HTTPS.

---

## Test Coverage

### Backend

| File | Tests | Key Coverage |
|------|-------|--------------|
| `test_main.py` | 10 | Health, CORS, rate limiting, AI safety, sanitized errors |
| `test_board_api.py` | 5 | CRUD, validation rejection |
| `test_ai_chat_api.py` | 4 | Chat flow, invalid output, unknown user |
| `test_ai_service.py` | 8 | Prompt building, JSON parsing, edge cases |
| `test_openrouter.py` | 6 | Content extraction, error paths, fallback |

80% coverage is enforced via `cov-fail-under=80` in `pyproject.toml`. `db.py` has no dedicated unit tests (only integration via API tests), which is sufficient for the simple queries but worth noting.

### Frontend

| File | Type | Key Coverage |
|------|------|--------------|
| `lib/auth.test.ts` | Unit | Credential validation |
| `lib/kanban.test.ts` | Unit | `moveCard` logic |
| `lib/api.test.ts` | Unit | Client-side fetch/save/chat errors |
| `components/AuthGate.test.tsx` | Component | Auth flow, retry, out-of-order saves, AI board updates |
| `components/KanbanBoard.test.tsx` | Component | Column render, rename, add/remove card |
| `tests/kanban.spec.ts` | E2E | Login, drag/drop, persistence, AI E2E |

Missing coverage: `KanbanBoard.tsx` drag-and-drop handlers, `db.py` initialization edge cases.

---

## Priority Summary

| Priority | Issue | Layer |
|----------|-------|-------|
| High | B1: `.env` not found in Docker | Backend |
| High | B4: Stale chat history | Frontend |
| Medium | B2: `OPENROUTER_MODEL` leakage | Backend |
| Medium | MI1: Missing username index | Backend |
| Low | MI3: Unused import | Frontend |
| Low | MI4: AuthGate size | Frontend |
| Low | MI5: No save spinner | Frontend |
| Info | B3: Rate limiter per-worker | Backend |
| Info | MI2: New connection per request | Backend |
