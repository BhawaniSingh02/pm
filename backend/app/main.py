import json
import logging
import os
import time
from collections import defaultdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.db import DEFAULT_DB_PATH, get_board_for_user, initialize_database, update_board_for_user
from app.models import AIChatRequest, AIChatResponse, BoardData
from app.ai_service import build_ai_prompt, parse_ai_response
from app.openrouter import OPENROUTER_MODEL, OpenRouterError, call_openrouter, _read_env_value

logger = logging.getLogger(__name__)

DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "static" / "frontend"

# H6: simple in-memory rate limiter (requests per window per remote IP).
_RATE_LIMIT_MAX = 10
_RATE_LIMIT_WINDOW = 60  # seconds
_rate_store: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(key: str) -> bool:
    now = time.time()
    timestamps = _rate_store[key]
    timestamps[:] = [t for t in timestamps if now - t < _RATE_LIMIT_WINDOW]
    if len(timestamps) >= _RATE_LIMIT_MAX:
        return False
    timestamps.append(now)
    return True


# H5: sanity-check AI board updates so the AI cannot silently delete most of the board.
def _validate_ai_board_update(old: BoardData, new: BoardData) -> None:
    old_card_ids = set(old.cards)
    new_card_ids = set(new.cards)
    deleted = old_card_ids - new_card_ids
    if len(old_card_ids) > 0 and len(deleted) > len(old_card_ids) // 2:
        raise ValueError(
            f"AI board update deleted more than half of existing cards: {sorted(deleted)}"
        )


def create_app(frontend_dist: Path | None = None, db_path: Path | None = None) -> FastAPI:
    app = FastAPI(title="Project Management MVP API")
    dist_dir = frontend_dist or Path(
        os.getenv("FRONTEND_DIST_DIR", str(DEFAULT_FRONTEND_DIST))
    )
    resolved_db_path = db_path or Path(os.getenv("PM_DB_PATH", str(DEFAULT_DB_PATH)))
    initialize_database(resolved_db_path)

    # H4: CORS — allow same origin only (tighten for production deployment).
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
        allow_methods=["GET", "PUT", "POST"],
        allow_headers=["Content-Type"],
        max_age=600,
    )

    # L9: warn at startup if the AI API key is absent.
    if not _read_env_value("OPENROUTER_API_KEY"):
        logger.warning("OPENROUTER_API_KEY is not set — /api/ai/chat and /api/ai/smoke will fail")

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/hello")
    def hello() -> dict[str, str]:
        return {"message": "hello from fastapi"}

    @app.get("/api/board", response_model=BoardData)
    def get_board(username: str = Query(..., min_length=1)) -> BoardData:
        board = get_board_for_user(resolved_db_path, username)
        if board is None:
            raise HTTPException(status_code=404, detail="User board not found.")
        return board

    @app.put("/api/board", response_model=BoardData)
    def update_board(
        board: BoardData, username: str = Query(..., min_length=1)
    ) -> BoardData:
        logger.info("Board update requested for user=%s", username)
        updated = update_board_for_user(resolved_db_path, username, board)
        if not updated:
            raise HTTPException(status_code=404, detail="User board not found.")
        return board

    @app.post("/api/ai/smoke")
    def ai_smoke_test() -> dict[str, str]:
        prompt = "2+2"
        try:
            answer = call_openrouter(prompt)
        except OpenRouterError as error:
            raise HTTPException(status_code=502, detail=str(error)) from error

        return {"model": OPENROUTER_MODEL, "prompt": prompt, "answer": answer}

    @app.post("/api/ai/chat", response_model=AIChatResponse)
    def ai_chat(request: AIChatRequest, req: Request) -> AIChatResponse:
        # H6: rate-limit AI calls per client IP.
        client_ip = req.client.host if req.client else "unknown"
        if not _check_rate_limit(client_ip):
            raise HTTPException(
                status_code=429,
                detail="Too many AI requests. Please wait before sending another message.",
            )

        board = get_board_for_user(resolved_db_path, request.username)
        if board is None:
            raise HTTPException(status_code=404, detail="User board not found.")

        prompt = build_ai_prompt(board, request.message, request.history)
        logger.info("AI chat request for user=%s", request.username)
        try:
            raw_answer = call_openrouter(prompt)
        except OpenRouterError as error:
            # M7: log full error server-side; return a sanitised message to the client.
            logger.error("OpenRouter error for user=%s: %s", request.username, error)
            raise HTTPException(status_code=502, detail="AI service is unavailable. Please try again later.") from error

        try:
            parsed = parse_ai_response(raw_answer)
        except (ValueError, json.JSONDecodeError) as error:
            logger.error("AI response parse error for user=%s: %s", request.username, error)
            raise HTTPException(
                status_code=502, detail="AI returned an unreadable response. Please try again."
            ) from error

        next_board = board
        board_updated = False
        if parsed.board_update is not None:
            # H5: sanity-check the AI's proposed board before persisting it.
            try:
                _validate_ai_board_update(board, parsed.board_update)
            except ValueError as error:
                logger.warning("AI board update rejected for user=%s: %s", request.username, error)
                raise HTTPException(
                    status_code=502, detail="AI returned an unsafe board update."
                ) from error

            updated = update_board_for_user(
                resolved_db_path, request.username, parsed.board_update
            )
            if not updated:
                raise HTTPException(status_code=404, detail="User board not found.")
            next_board = parsed.board_update
            board_updated = True

        return AIChatResponse(
            reply=parsed.reply,
            board_updated=board_updated,
            board=next_board,
        )

    if dist_dir.exists():
        app.mount("/", StaticFiles(directory=dist_dir, html=True), name="frontend")
    else:
        @app.get("/", response_class=HTMLResponse)
        def root() -> str:
            return """
<!doctype html>
<html lang="en">
  <head><meta charset="UTF-8"><title>Frontend Not Built</title></head>
  <body>
    <h1>Frontend build not found</h1>
    <p>Expected static export at <code>backend/static/frontend</code>.</p>
    <p>Run <code>cd frontend &amp;&amp; npm run build</code> then copy
       <code>frontend/out</code> to <code>backend/static/frontend</code>.</p>
  </body>
</html>
"""

    return app


app = create_app()
