# Code Review

**Date:** 2026-03-20
**Scope:** Full stack — frontend (Next.js/TypeScript), backend (FastAPI/Python), Docker

---

## Summary

The codebase is well-structured for an MVP. Architecture is clean, separation of concerns is good, and several non-obvious correctness problems (out-of-order saves, atomic DB upserts, bcrypt timing safety, AI board sanity checks) have been handled thoughtfully. The findings below are ordered roughly by severity.

---

## Findings

### 1. Any authenticated user can read any other user's board
**Severity: High**
**Files:** `backend/app/main.py:79`, `backend/app/main.py:86`

`GET /api/board?username=alice` returns Alice's board regardless of who is calling. The backend does not verify that the requesting party is the named user. Because auth is frontend-only by design, any logged-in user can substitute any username in the query string and read (or overwrite) any board. This is intentional for the MVP, but should be documented as a known gap and addressed before any multi-user deployment.

---

### 2. Credentials are in the client bundle
**Severity: High**
**File:** `frontend/src/lib/auth.ts:4`

```typescript
export const MVP_PASSWORD = "password";
```

`MVP_PASSWORD` is exported from source and compiled into the JavaScript bundle. Anyone opening DevTools → Sources can read it. This is expected for a hardcoded MVP auth, but the constant should at minimum not be exported (nothing outside `auth.ts` needs it), and this should be documented as a security limitation.

---

### 3. Column rename triggers a save on every keystroke
**Severity: High (functional correctness + cost)**
**Files:** `frontend/src/components/KanbanColumn.tsx:44`, `frontend/src/components/AuthGate.tsx:87`

```tsx
onChange={(event) => onRename(column.id, event.target.value)}
```

`onChange` fires on each character typed → `handleRenameColumn` → `applyBoardUpdate` → `onBoardChange` → `handleBoardChange` → `saveBoard` (API call). Typing a 10-character column name fires 10 PUT requests. This should be debounced or saved on blur/Enter.

---

### 4. Side effect called inside a `setState` updater
**Severity: Medium**
**File:** `frontend/src/components/KanbanBoard.tsx:60-65`

```typescript
const applyBoardUpdate = (updater: (previous: BoardData) => BoardData) => {
  setBoard((previous) => {
    const next = updater(previous);
    onBoardChange?.(next);   // ← side effect inside setState updater
    return next;
  });
};
```

React's documentation explicitly prohibits side effects inside `setState` updater functions. In StrictMode, updaters are called twice (the second call is discarded), which would trigger two `onBoardChange` calls — i.e., two save API calls — per board change. The side effect should be moved to a `useEffect` that watches `board`.

---

### 5. SQLite data is lost on container restart
**Severity: Medium**
**File:** `Dockerfile`

The database is written inside the container at `backend/data/pm.db`. No Docker volume is declared or mounted. Every `docker stop` / `docker rm` or image rebuild discards all user data. A volume mount (`-v pm-data:/app/backend/data`) or a `VOLUME` instruction in the Dockerfile is needed to persist data.

---

### 6. `chatMessages` closure captures stale state — latest message missing from AI history
**Severity: Medium**
**File:** `frontend/src/components/AuthGate.tsx:132-137`

```typescript
setChatMessages((prev) => [...prev, userMessage]);   // queued state update
// ...
const result = await sendAIChat(username, message, chatMessages);  // ← stale closure
```

`chatMessages` in the closure still refers to the list *before* the user message was appended. The history sent to the backend does not include the message just typed. The AI receives all prior turns but not the current one (the current one arrives separately as `message`, so the AI still sees it — but history is off by one). This becomes visible in long conversations where the AI's history is one turn behind. Fix: pass `[...chatMessages, userMessage]` explicitly instead of relying on state.

---

### 7. AI chat history is unbounded
**Severity: Medium**
**Files:** `backend/app/models.py:50`, `backend/app/ai_service.py:23`

```python
history: list[ChatMessage] = Field(default_factory=list)
```

There is no maximum on `history` length. A client can send arbitrarily large histories, inflating prompt size and LLM API costs without limit. A reasonable cap (e.g., `max_length=100` or keeping only the last N turns) should be enforced.

---

### 8. Private function imported across module boundary
**Severity: Low**
**File:** `backend/app/main.py:16`

```python
from app.openrouter import OPENROUTER_MODEL, OpenRouterError, call_openrouter, _read_env_value
```

`_read_env_value` is a private helper (underscore-prefixed convention in Python). Importing it in `main.py` for the startup API key check breaks the encapsulation intended by that naming. The check should be exposed as a public function (e.g., `has_api_key()`) or the warning should be moved inside `openrouter.py` itself.

---

### 9. `useMemo` for `stableBoard` is a no-op
**Severity: Low**
**File:** `frontend/src/components/AuthGate.tsx:162`

```typescript
const stableBoard = useMemo(() => board, [board]);
```

`useMemo(() => x, [x])` always returns `x` — it memoizes the identity of a value that is already stable (React state only changes by reference on `setState`). The comment says it prevents `KanbanBoard`'s `useEffect` from firing needlessly, but `board` itself is already a stable reference between renders that don't call `setBoard`. This line can be removed.

---

### 10. Delete button is nested inside the drag handle
**Severity: Low**
**File:** `frontend/src/components/KanbanCard.tsx:29-31, 42-49`

```tsx
<article
  {...attributes}
  {...listeners}   // drag listeners on the whole card
>
  ...
  <button onClick={() => onDelete(card.id)}>Remove</button>
```

The drag `listeners` are spread on the `<article>`, which includes the "Remove" button. The `activationConstraint: { distance: 6 }` prevents accidental drags on click, but on touch devices or slow pointer events, a delete click can still activate the drag. The drag handle should be limited to a dedicated grip element, or the delete button should call `event.stopPropagation()` to prevent drag activation.

---

### 11. Default board data is duplicated
**Severity: Low**
**Files:** `frontend/src/lib/kanban.ts:18-72`, `backend/app/db.py:15-71`

The identical 8-card, 5-column default board is defined in two places. They are currently in sync, but a future edit to one without updating the other creates a mismatch between what a new user sees (served from the backend default) and what the frontend fallback renders if the API is unavailable. Consider making the backend the single source of truth and removing `initialData` from the frontend, or at least adding a comment cross-referencing the two.

---

### 12. `assertBoardData` is a shallow type guard
**Severity: Low**
**File:** `frontend/src/lib/api.ts:21-30`

```typescript
function assertBoardData(obj: unknown): asserts obj is BoardData {
  if (
    !obj ||
    typeof obj !== "object" ||
    !Array.isArray((obj as Record<string, unknown>).columns) ||
    typeof (obj as Record<string, unknown>).cards !== "object"
  ) { ... }
}
```

This only verifies that `columns` is an array and `cards` is an object. A response with `columns: []` and `cards: null` would pass. Pydantic on the backend validates the full shape before returning, so in practice this is safe — but if the backend ever changes or an intermediate proxy returns partial data, the assertion won't catch it. The function name implies stricter validation than it provides.

---

### 13. No Dockerfile `HEALTHCHECK`
**Severity: Low**
**File:** `Dockerfile`

Without a `HEALTHCHECK` instruction, Docker and orchestrators (Compose, ECS, etc.) cannot distinguish a starting container from a healthy one. Adding a health check aligned with the existing `/api/health` endpoint would improve operational reliability:

```dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD curl -f http://localhost:8000/api/health || exit 1
```

---

### 14. AI prompt mixes JSON history with a plain-string user message
**Severity: Low**
**File:** `backend/app/ai_service.py:17-25`

```python
return (
    "...schema...\n"
    f"Conversation history JSON: {json.dumps(history_payload)}\n"
    f"Latest user message: {user_message}"   # ← string, not JSON
)
```

The conversation history is serialized as JSON, but the latest user message is appended as a raw string at the end. This inconsistency means the model must parse two different formats in one prompt. Appending the user message as the last entry in the history array would be more consistent and may improve model compliance.

---

### 15. In-memory rate limiter is not shared across workers
**Severity: Note**
**File:** `backend/app/main.py:25`

`_rate_store` is a module-level dict. If uvicorn is started with `--workers N > 1`, each worker process has its own independent rate store, making the effective limit `N × 10` requests per minute. This is fine for single-worker local/Docker use but should be noted if the app is ever deployed with multiple workers or behind a load balancer.

---

## What's Working Well

- **bcrypt password hashing** with timing-safe comparison (`db.py:74`)
- **Atomic upsert** in `update_board_for_user` eliminates TOCTOU race (`db.py:180`)
- **Out-of-order save sequencing** with `latestSaveIdRef` prevents stale responses from reverting newer UI state (`AuthGate.tsx:31, 93-101`)
- **AI board sanity check** rejects updates that delete more than half the cards (`main.py:39-46`)
- **Error sanitization** — full errors are logged server-side; clients receive generic messages (`main.py:124-126`)
- **Robust JSON extraction** using `JSONDecoder.raw_decode` handles markdown fences and trailing prose (`ai_service.py:28-51`)
- **`crypto.randomUUID()`** for collision-resistant card IDs (`kanban.ts:165`)
- **CORS restricted** to localhost only (`main.py:60`)
- **80% coverage gates** enforced in both frontend (Vitest) and backend (pytest)
- **Foreign key constraints** enabled on every SQLite connection (`db.py:81`)
- **Fallback model** for OpenRouter rate limits with paid-model warning (`openrouter.py:69-72`)
