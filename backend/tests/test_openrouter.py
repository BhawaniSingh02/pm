from unittest.mock import Mock

import httpx
import pytest

from app import openrouter
from app.openrouter import OpenRouterError, _extract_content, call_openrouter


def test_extract_content_string() -> None:
    assert _extract_content("hello") == "hello"


def test_extract_content_chunks() -> None:
    chunks = [
        {"type": "text", "text": "4"},
        {"type": "text", "text": " is the answer"},
    ]
    assert _extract_content(chunks) == "4 is the answer"


def test_call_openrouter_success(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openrouter, "_read_env_value", lambda _: "key")
    fake_response = Mock()
    fake_response.status_code = 200
    fake_response.json.return_value = {
        "choices": [{"message": {"content": [{"type": "text", "text": "4"}]}}]
    }
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: fake_response)

    answer = call_openrouter("2+2")
    assert answer == "4"


def test_call_openrouter_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openrouter, "_read_env_value", lambda _: None)
    with pytest.raises(OpenRouterError, match="OPENROUTER_API_KEY"):
        call_openrouter("2+2")


def test_call_openrouter_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(openrouter, "_read_env_value", lambda _: "key")

    def _raise(*args, **kwargs):
        raise httpx.HTTPError("boom")

    monkeypatch.setattr(httpx, "post", _raise)
    with pytest.raises(OpenRouterError, match="request failed"):
        call_openrouter("2+2")


def test_call_openrouter_falls_back_after_rate_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(openrouter, "_read_env_value", lambda _: "key")
    first = Mock()
    first.status_code = 429
    first.text = "rate limit"
    second = Mock()
    second.status_code = 200
    second.json.return_value = {
        "choices": [{"message": {"content": [{"type": "text", "text": "4"}]}}]
    }
    responses = iter([first, second])
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(openrouter.time, "sleep", lambda _: None)

    answer = call_openrouter("2+2")
    assert answer == "4"
