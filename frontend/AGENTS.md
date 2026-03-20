# Frontend Agent Notes

## Purpose

This frontend is a Next.js Kanban MVP demo. It currently runs as a standalone frontend app and is not yet integrated with the backend or Docker runtime.

## Stack

- Next.js 16 (App Router)
- React 19 + TypeScript
- Tailwind CSS v4
- `@dnd-kit` for drag and drop
- Vitest + Testing Library for unit/component tests
- Playwright for end-to-end tests

## Current architecture

- Entry page: `src/app/page.tsx`
  - Renders `AuthGate`, which controls login vs board rendering.
- Global layout: `src/app/layout.tsx`
  - Sets Google fonts (`Space Grotesk`, `Manrope`) and metadata.
- Styling/theme: `src/app/globals.css`
  - Defines the project color variables:
    - `--accent-yellow: #ecad0a`
    - `--primary-blue: #209dd7`
    - `--secondary-purple: #753991`
    - `--navy-dark: #032147`
    - `--gray-text: #888888`

## Domain model and board logic

- File: `src/lib/kanban.ts`
- Defines:
  - `Card`
  - `Column`
  - `BoardData`
- Contains:
  - `initialData` (in-memory seed board with 5 columns and starter cards)
  - `moveCard(columns, activeId, overId)` drag/drop placement logic
  - `createId(prefix)` helper for client-side IDs

## API integration

- File: `src/lib/api.ts`
- Frontend now calls backend endpoints:
  - `GET /api/board?username=<name>` to load board
  - `PUT /api/board?username=<name>` to save board
  - `POST /api/ai/chat` for chat + optional board update
- API failures are surfaced in UI with simple retry/save-error states.

## Component map

- `src/components/AuthGate.tsx`
  - Reads auth state from `localStorage`.
  - Shows `LoginForm` until successful authentication.
  - Loads board from backend API after authentication.
  - Renders `KanbanBoard` when board fetch succeeds.
  - Clears auth state on logout.
  - Sends chat prompts to backend AI endpoint and applies AI board updates.

- `src/components/LoginForm.tsx`
  - Login form with username/password fields.
  - Calls `onLogin` callback and shows invalid-credentials error.

- `src/components/KanbanBoard.tsx`
  - Owns board state (`useState`) from API-loaded initial board.
  - Configures DnD sensors and `DndContext`.
  - Handles:
    - drag start/end
    - column rename
    - add card
    - delete card
    - logout button (when provided `onLogout`)
  - Emits board changes so parent can persist updates to backend.
  - Hosts the AI sidebar widget in desktop/mobile layout.

- `src/components/AIChatSidebar.tsx`
  - Displays conversation history.
  - Provides new message input + send action.
  - Shows AI loading and error states.
  - Renders board header and one `KanbanColumn` per column.

- `src/components/KanbanColumn.tsx`
  - Column drop zone (`useDroppable`) and sortable card context.
  - Editable title input.
  - Renders cards and empty-column drop hint.
  - Includes `NewCardForm`.

- `src/components/KanbanCard.tsx`
  - Sortable draggable card (`useSortable`).
  - Displays card title/details.
  - Remove button triggers delete callback.

- `src/components/NewCardForm.tsx`
  - Toggleable add-card form.
  - Requires non-empty title.
  - Supports optional details.

- `src/components/KanbanCardPreview.tsx`
  - Drag overlay visual for active card.

## Testing status

- Unit/component tests:
  - `src/lib/api.test.ts` covers board fetch/save client behavior.
  - `src/lib/auth.test.ts` covers credential validation.
  - `src/components/AuthGate.test.tsx` covers:
    - default login screen
    - invalid credential rejection
    - successful login and logout
    - session restore from `localStorage`
    - board load failure + retry state
    - AI reply rendering and AI-triggered board update
  - `src/lib/kanban.test.ts` covers `moveCard` basics.
  - `src/components/KanbanBoard.test.tsx` covers:
    - rendering columns
    - renaming a column
    - adding/removing a card

- E2E tests:
  - `tests/kanban.spec.ts` covers:
    - login required at `/`
    - invalid credential error
    - login + logout flow
    - board loads
    - add a card
    - drag card between columns
    - persistence across page reload
    - AI chat reply + AI-driven board update in UI

## Commands

- Install: `npm install`
- Dev server: `npm run dev`
- Unit tests: `npm run test:unit`
- E2E tests: `npm run test:e2e`
- All tests: `npm run test:all`

## Current constraints and implications

- Auth is frontend-only and hardcoded to `user` / `password`.
- Auth state is stored in browser `localStorage`.
- Board data is fetched/saved through backend API.
- Board persistence now survives page reload.
- Chat/AI integration is not implemented yet.
- AI sidebar integration is implemented and connected to backend `/api/ai/chat`.

## Guidance for upcoming parts

- Keep this frontend behavior stable while integrating backend persistence.
- Add tests as behavior changes; target >= 80% unit coverage in changed modules.
- Preserve current color variables and visual style unless user asks for design changes.
