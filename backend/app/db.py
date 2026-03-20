import json
import logging
import os
import sqlite3
from pathlib import Path

import bcrypt

from app.models import BoardData

logger = logging.getLogger(__name__)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "pm.db"

DEFAULT_BOARD = BoardData.model_validate(
    {
        "columns": [
            {"id": "col-backlog", "title": "Backlog", "cardIds": ["card-1", "card-2"]},
            {"id": "col-discovery", "title": "Discovery", "cardIds": ["card-3"]},
            {
                "id": "col-progress",
                "title": "In Progress",
                "cardIds": ["card-4", "card-5"],
            },
            {"id": "col-review", "title": "Review", "cardIds": ["card-6"]},
            {"id": "col-done", "title": "Done", "cardIds": ["card-7", "card-8"]},
        ],
        "cards": {
            "card-1": {
                "id": "card-1",
                "title": "Align roadmap themes",
                "details": "Draft quarterly themes with impact statements and metrics.",
            },
            "card-2": {
                "id": "card-2",
                "title": "Gather customer signals",
                "details": "Review support tags, sales notes, and churn feedback.",
            },
            "card-3": {
                "id": "card-3",
                "title": "Prototype analytics view",
                "details": "Sketch initial dashboard layout and key drill-downs.",
            },
            "card-4": {
                "id": "card-4",
                "title": "Refine status language",
                "details": "Standardize column labels and tone across the board.",
            },
            "card-5": {
                "id": "card-5",
                "title": "Design card layout",
                "details": "Add hierarchy and spacing for scanning dense lists.",
            },
            "card-6": {
                "id": "card-6",
                "title": "QA micro-interactions",
                "details": "Verify hover, focus, and loading states.",
            },
            "card-7": {
                "id": "card-7",
                "title": "Ship marketing page",
                "details": "Final copy approved and asset pack delivered.",
            },
            "card-8": {
                "id": "card-8",
                "title": "Close onboarding sprint",
                "details": "Document release notes and share internally.",
            },
        },
    }
)

# H1: bcrypt replaces SHA-256 (bcrypt.checkpw is also timing-safe, fixing M1).
def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _connect(db_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON;")
    return connection


def initialize_database(db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # H3: seed credentials from environment variables.
    seed_username = os.getenv("SEED_USERNAME", "user")
    seed_password = os.getenv("SEED_PASSWORD", "password")
    if seed_password == "password":
        logger.warning(
            "Using default seed password. Set SEED_PASSWORD env var for production."
        )

    connection = _connect(db_path)
    try:
        connection.executescript(
            """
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
            PRAGMA user_version = 1;
            """
        )

        connection.execute(
            """
            INSERT OR IGNORE INTO users (username, password_hash)
            VALUES (?, ?)
            """,
            (seed_username, hash_password(seed_password)),
        )

        user_row = connection.execute(
            "SELECT id FROM users WHERE username = ?", (seed_username,)
        ).fetchone()
        if user_row is None:
            return

        connection.execute(
            """
            INSERT OR IGNORE INTO boards (user_id, board_json)
            VALUES (?, ?)
            """,
            (user_row["id"], DEFAULT_BOARD.model_dump_json()),
        )
        connection.commit()
        logger.info("Database initialised at %s", db_path)
    finally:
        connection.close()


def get_board_for_user(db_path: Path, username: str) -> BoardData | None:
    connection = _connect(db_path)
    try:
        row = connection.execute(
            """
            SELECT b.board_json
            FROM boards b
            JOIN users u ON u.id = b.user_id
            WHERE u.username = ?
            """,
            (username,),
        ).fetchone()
    finally:
        connection.close()

    if row is None:
        return None

    return BoardData.model_validate(json.loads(row["board_json"]))


def update_board_for_user(db_path: Path, username: str, board: BoardData) -> bool:
    connection = _connect(db_path)
    try:
        user_row = connection.execute(
            "SELECT id FROM users WHERE username = ?", (username,)
        ).fetchone()
        if user_row is None:
            return False

        # M3: single atomic upsert eliminates the TOCTOU race between UPDATE and INSERT.
        connection.execute(
            """
            INSERT INTO boards (user_id, board_json, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(user_id) DO UPDATE SET
              board_json = excluded.board_json,
              updated_at = CURRENT_TIMESTAMP
            """,
            (user_row["id"], board.model_dump_json()),
        )
        connection.commit()
        logger.debug("Board saved for user %s", username)
    finally:
        connection.close()

    return True
