import json
import shutil
import uuid
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app, _check_rate_limit, _rate_store
import app.main as main_module


def _temp_dir(prefix: str) -> Path:
    path = Path("backend") / ".test_runtime" / f"{prefix}-{uuid.uuid4().hex}"
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_root_serves_exported_frontend() -> None:
    runtime_dir = _temp_dir("frontend")
    dist_dir = runtime_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    (dist_dir / "index.html").write_text(
        "<html><body><h1>Kanban Studio</h1></body></html>", encoding="utf-8"
    )
    db_path = runtime_dir / "pm.db"
    client = TestClient(create_app(frontend_dist=dist_dir, db_path=db_path))

    response = client.get("/")
    assert response.status_code == 200
    assert "Kanban Studio" in response.text
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_root_dev_placeholder_has_build_instructions() -> None:
    runtime_dir = _temp_dir("placeholder")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    response = client.get("/")
    assert response.status_code == 200
    assert "npm run build" in response.text
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_health_endpoint() -> None:
    runtime_dir = _temp_dir("health")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )

    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_hello_endpoint() -> None:
    runtime_dir = _temp_dir("hello")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )

    response = client.get("/api/hello")
    assert response.status_code == 200
    assert response.json() == {"message": "hello from fastapi"}
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_static_assets_are_served() -> None:
    runtime_dir = _temp_dir("assets")
    dist_dir = runtime_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)
    (dist_dir / "index.html").write_text("<html>ok</html>", encoding="utf-8")
    next_static_dir = dist_dir / "_next" / "static"
    next_static_dir.mkdir(parents=True)
    (next_static_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    client = TestClient(create_app(frontend_dist=dist_dir, db_path=runtime_dir / "pm.db"))
    response = client.get("/_next/static/app.js")

    assert response.status_code == 200
    assert "console.log" in response.text
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_ai_smoke_endpoint_success(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_dir("ai-smoke-ok")
    monkeypatch.setattr(main_module, "call_openrouter", lambda prompt: "4")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )

    response = client.post("/api/ai/smoke")
    assert response.status_code == 200
    payload = response.json()
    assert payload["prompt"] == "2+2"
    assert payload["answer"] == "4"
    shutil.rmtree(runtime_dir, ignore_errors=True)


def test_ai_smoke_endpoint_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_dir("ai-smoke-fail")

    def _raise(_: str) -> str:
        raise main_module.OpenRouterError("failed upstream")

    monkeypatch.setattr(main_module, "call_openrouter", _raise)
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )

    response = client.post("/api/ai/smoke")
    assert response.status_code == 502
    assert "failed upstream" in response.json()["detail"]
    shutil.rmtree(runtime_dir, ignore_errors=True)


# H4: CORS header tests.
def test_cors_header_present_for_allowed_origin() -> None:
    runtime_dir = _temp_dir("cors")
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    response = client.get(
        "/api/health", headers={"Origin": "http://localhost:8000"}
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" in response.headers
    shutil.rmtree(runtime_dir, ignore_errors=True)


# H6: rate limiting tests.
def test_rate_limiter_allows_requests_within_limit() -> None:
    key = f"test-ip-{uuid.uuid4().hex}"
    _rate_store.pop(key, None)
    for _ in range(main_module._RATE_LIMIT_MAX):
        assert _check_rate_limit(key) is True


def test_rate_limiter_blocks_after_limit_exceeded() -> None:
    key = f"test-ip-{uuid.uuid4().hex}"
    _rate_store.pop(key, None)
    for _ in range(main_module._RATE_LIMIT_MAX):
        _check_rate_limit(key)
    assert _check_rate_limit(key) is False


def test_ai_chat_returns_429_when_rate_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    runtime_dir = _temp_dir("rate-limit")
    monkeypatch.setattr(
        main_module, "call_openrouter", lambda _: '{"reply":"hi","board_update":null}'
    )
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    # Exhaust the rate limit for testclient's default IP.
    for _ in range(main_module._RATE_LIMIT_MAX):
        client.post("/api/ai/chat", json={"username": "user", "message": "hi", "history": []})
    response = client.post(
        "/api/ai/chat", json={"username": "user", "message": "hi", "history": []}
    )
    assert response.status_code == 429
    shutil.rmtree(runtime_dir, ignore_errors=True)


# H5: AI board sanity check test.
def test_ai_chat_rejects_board_update_that_deletes_most_cards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_dir = _temp_dir("ai-sanity")
    _rate_store.pop("testclient", None)
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    # Return a board_update with only one card (original has 8).
    destructive_board = {
        "columns": [{"id": "col-backlog", "title": "Backlog", "cardIds": ["card-1"]}],
        "cards": {"card-1": {"id": "card-1", "title": "Kept", "details": "Only one left."}},
    }
    payload = json.dumps({"reply": "Trimmed board", "board_update": destructive_board})
    monkeypatch.setattr(main_module, "call_openrouter", lambda _: payload)

    response = client.post(
        "/api/ai/chat", json={"username": "user", "message": "trim", "history": []}
    )
    assert response.status_code == 502
    assert "unsafe" in response.json()["detail"]
    shutil.rmtree(runtime_dir, ignore_errors=True)


# M7: sanitized error message test.
def test_ai_chat_openrouter_error_returns_generic_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime_dir = _temp_dir("ai-sanitized-error")
    _rate_store.pop("testclient", None)

    def _raise(_: str) -> str:
        raise main_module.OpenRouterError("secret api key detail abc123")

    monkeypatch.setattr(main_module, "call_openrouter", _raise)
    client = TestClient(
        create_app(frontend_dist=runtime_dir / "missing", db_path=runtime_dir / "pm.db")
    )
    response = client.post(
        "/api/ai/chat", json={"username": "user", "message": "hi", "history": []}
    )
    assert response.status_code == 502
    detail = response.json()["detail"]
    # The raw exception message must NOT be leaked to the client.
    assert "secret api key detail abc123" not in detail
    assert "unavailable" in detail.lower()
    shutil.rmtree(runtime_dir, ignore_errors=True)
