import json
import shutil
import sqlite3
import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app


def _temp_runtime_dir(prefix: str) -> Path:
    path = Path("backend") / ".test_runtime" / f"{prefix}-{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_db_initializes_and_seeds_default_user_board() -> None:
    runtime_dir = _temp_runtime_dir("seed")
    db_path = runtime_dir / "pm.db"
    client = TestClient(create_app(frontend_dist=runtime_dir / "missing", db_path=db_path))

    response = client.get("/api/board", params={"username": "user"})
    assert response.status_code == 200
    body = response.json()
    assert len(body["columns"]) == 5
    assert "card-1" in body["cards"]
    assert db_path.exists()

    connection = sqlite3.connect(db_path)
    try:
        row = connection.execute("PRAGMA user_version").fetchone()
        assert row is not None
        assert row[0] == 1
    finally:
        connection.close()

    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_get_board_for_unknown_user_returns_404() -> None:
    runtime_dir = _temp_runtime_dir("unknown")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )

    response = client.get("/api/board", params={"username": "nobody"})
    assert response.status_code == 404
    assert response.json()["detail"] == "User board not found."
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_put_board_updates_existing_user_board() -> None:
    runtime_dir = _temp_runtime_dir("update")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    original = client.get("/api/board", params={"username": "user"}).json()
    original["columns"][0]["title"] = "Updated Backlog"

    update_response = client.put(
        "/api/board",
        params={"username": "user"},
        json=original,
    )
    assert update_response.status_code == 200
    assert update_response.json()["columns"][0]["title"] == "Updated Backlog"

    fetch_response = client.get("/api/board", params={"username": "user"})
    assert fetch_response.status_code == 200
    assert fetch_response.json()["columns"][0]["title"] == "Updated Backlog"
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_put_board_for_unknown_user_returns_404() -> None:
    runtime_dir = _temp_runtime_dir("update-unknown")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    payload = client.get("/api/board", params={"username": "user"}).json()

    response = client.put("/api/board", params={"username": "ghost"}, json=payload)
    assert response.status_code == 404
    assert response.json()["detail"] == "User board not found."
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_put_board_rejects_invalid_card_references() -> None:
    runtime_dir = _temp_runtime_dir("invalid")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    payload = {
        "columns": [{"id": "col-a", "title": "A", "cardIds": ["missing-card"]}],
        "cards": {},
    }

    response = client.put("/api/board", params={"username": "user"}, json=payload)
    assert response.status_code == 422
    body = response.json()
    error_text = json.dumps(body)
    assert "Column cardIds must reference existing cards." in error_text
    shutil.rmtree(runtime_dir, ignore_errors=True)
