import json
from typing import Any

from app.models import AIModelResponse, BoardData, ChatMessage


def build_ai_prompt(
    board: BoardData, user_message: str, history: list[ChatMessage]
) -> str:
    history_payload = [{"role": item.role, "content": item.content} for item in history]
    board_payload = board.model_dump()
    schema = {
        "reply": "string",
        "board_update": "object|null (must match current board shape if present)",
    }

    return (
        "You are a kanban assistant.\n"
        "Return ONLY strict JSON with keys: reply, board_update.\n"
        "If no board change is needed, set board_update to null.\n"
        f"Schema: {json.dumps(schema)}\n"
        f"Current board JSON: {json.dumps(board_payload)}\n"
        f"Conversation history JSON: {json.dumps(history_payload)}\n"
        f"Latest user message: {user_message}"
    )


def _extract_json_object(raw_text: str) -> str:
    # Strip markdown code fences (``` or ```json).
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3 and lines[-1].startswith("```"):
            inner = "\n".join(lines[1:-1]).strip()
            if inner.startswith("json"):
                inner = inner[4:].strip()
            text = inner

    # M2: use JSONDecoder.raw_decode to find the first valid JSON object in the
    # text, rather than naive first-{ / last-} slicing which breaks on nested
    # braces or trailing prose.
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch == "{":
            try:
                obj, _ = decoder.raw_decode(text, i)
                return json.dumps(obj)
            except json.JSONDecodeError:
                continue

    raise ValueError("AI response did not contain a JSON object.")


def parse_ai_response(raw_text: str) -> AIModelResponse:
    json_str = _extract_json_object(raw_text)
    payload: Any = json.loads(json_str)
    if not isinstance(payload, dict) or "reply" not in payload:
        raise ValueError("AI response JSON is missing required 'reply' field.")
    return AIModelResponse.model_validate(payload)
