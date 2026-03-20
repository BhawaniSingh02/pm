import pytest

from app.ai_service import build_ai_prompt, parse_ai_response
from app.db import DEFAULT_BOARD
from app.models import ChatMessage


def test_build_ai_prompt_contains_context() -> None:
    prompt = build_ai_prompt(
        DEFAULT_BOARD,
        "Move one card to Done",
        [ChatMessage(role="user", content="hello")],
    )
    assert "Current board JSON" in prompt
    assert "Conversation history JSON" in prompt
    assert "Move one card to Done" in prompt


def test_parse_ai_response_valid_json() -> None:
    result = parse_ai_response('{"reply":"Done","board_update":null}')
    assert result.reply == "Done"
    assert result.board_update is None


def test_parse_ai_response_rejects_missing_json() -> None:
    with pytest.raises(ValueError, match="JSON object"):
        parse_ai_response("no json here")


# M10: edge cases for AI response parsing.

def test_parse_ai_response_rejects_missing_reply_field() -> None:
    with pytest.raises((ValueError, Exception)):
        parse_ai_response('{"board_update": null}')


def test_parse_ai_response_handles_markdown_code_fence() -> None:
    raw = '```json\n{"reply":"ok","board_update":null}\n```'
    result = parse_ai_response(raw)
    assert result.reply == "ok"


def test_parse_ai_response_handles_code_fence_without_language() -> None:
    raw = '```\n{"reply":"ok","board_update":null}\n```'
    result = parse_ai_response(raw)
    assert result.reply == "ok"


def test_parse_ai_response_extracts_json_from_prose() -> None:
    raw = 'Sure! Here is the update: {"reply":"done","board_update":null} Hope that helps.'
    result = parse_ai_response(raw)
    assert result.reply == "done"


def test_parse_ai_response_handles_nested_braces_in_prose() -> None:
    raw = 'Note: {this is not json} {"reply":"ok","board_update":null}'
    result = parse_ai_response(raw)
    assert result.reply == "ok"


def test_parse_ai_response_rejects_entirely_invalid_json() -> None:
    with pytest.raises(ValueError):
        parse_ai_response("{ not valid json at all !!!")
