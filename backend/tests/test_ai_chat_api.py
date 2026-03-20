import shutil
import uuid
from pathlib import Path
import json

import pytest
from fastapi.testclient import TestClient

import app.main as main_module
from app.main import create_app, _rate_store


def _temp_runtime_dir(prefix: str) -> Path:
    path = Path("backend") / ".test_runtime" / f"{prefix}-{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _make_client(runtime_dir: Path, monkeypatch: pytest.MonkeyPatch, response_json: str) -> TestClient:
    monkeypatch.setattr(main_module, "call_openrouter", lambda _: response_json)
    return TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )


def _clear_rate_limit(client: TestClient) -> None:
    # Reset rate limit for the testclient's IP so tests don't interfere with each other.
    host = "testclient"
    _rate_store.pop(host, None)


def test_ai_chat_returns_reply_without_update(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_runtime_dir("ai-chat-no-update")
    client = _make_client(runtime_dir, monkeypatch, '{"reply":"Hello","board_update":null}')
    _clear_rate_limit(client)

    response = client.post(
        "/api/ai/chat",
        json={"username": "user", "message": "Hi", "history": []},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Hello"
    assert body["board_updated"] is False
    assert "columns" in body["board"]
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_ai_chat_updates_and_persists_board(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_runtime_dir("ai-chat-update")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    _clear_rate_limit(client)
    board = client.get("/api/board", params={"username": "user"}).json()
    board["columns"][0]["title"] = "AI Updated"
    payload = json.dumps({"reply": "Updated", "board_update": board})
    monkeypatch.setattr(main_module, "call_openrouter", lambda _: payload)

    response = client.post(
        "/api/ai/chat",
        json={"username": "user", "message": "Rename", "history": []},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["board_updated"] is True
    assert body["board"]["columns"][0]["title"] == "AI Updated"

    persisted = client.get("/api/board", params={"username": "user"}).json()
    assert persisted["columns"][0]["title"] == "AI Updated"
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_ai_chat_rejects_invalid_ai_output(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_runtime_dir("ai-chat-invalid")
    client = _make_client(runtime_dir, monkeypatch, "not-json")
    _clear_rate_limit(client)

    response = client.post(
        "/api/ai/chat",
        json={"username": "user", "message": "test", "history": []},
    )
    assert response.status_code == 502
    assert "unreadable" in response.json()["detail"]
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_ai_chat_unknown_user(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_runtime_dir("ai-chat-unknown")
    client = _make_client(runtime_dir, monkeypatch, '{"reply":"nope","board_update":null}')
    _clear_rate_limit(client)

    response = client.post(
        "/api/ai/chat",
        json={"username": "ghost", "message": "test", "history": []},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "User board not found."
    shutil.rmtree(runtime_dir, ignore_errors=True)
