import json
import logging
import os
import time
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
PRIMARY_MODEL = "openai/gpt-oss-120b:free"
FALLBACK_MODEL = "openai/gpt-oss-120b"
OPENROUTER_MODEL = FALLBACK_MODEL

# L8: named constants instead of inline magic numbers.
_REQUEST_TIMEOUT_SECONDS = 30.0
_RATE_LIMIT_RETRY_SLEEP_SECONDS = 0.4
_ERROR_BODY_LOG_LIMIT = 300


class OpenRouterError(Exception):
    pass


def _read_env_value(name: str) -> str | None:
    env_value = os.getenv(name)
    if env_value:
        return env_value

    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.exists():
        return None

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        if key.strip() != name:
            continue
        parsed = value.strip().strip('"').strip("'")
        return parsed or None
    return None


def _extract_content(raw_content: object) -> str:
    if isinstance(raw_content, str):
        return raw_content
    if isinstance(raw_content, list):
        parts: list[str] = []
        for chunk in raw_content:
            if isinstance(chunk, dict) and chunk.get("type") == "text":
                text = chunk.get("text")
                if isinstance(text, str):
                    parts.append(text)
        return "".join(parts).strip()
    return ""


def call_openrouter(prompt: str) -> str:
    api_key = _read_env_value("OPENROUTER_API_KEY")
    if not api_key:
        raise OpenRouterError("OPENROUTER_API_KEY is not configured.")

    models_to_try = [PRIMARY_MODEL, FALLBACK_MODEL]
    errors: list[str] = []

    for index, model in enumerate(models_to_try):
        # L2: warn when the paid fallback model is used.
        if model == FALLBACK_MODEL and index > 0:
            logger.warning("Falling back to paid model %s after primary was rate-limited", FALLBACK_MODEL)

        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
        }

        try:
            response = httpx.post(
                OPENROUTER_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=_REQUEST_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as error:
            errors.append(f"{model}: request failed: {error}")
            continue

        if response.status_code == 429 and index < len(models_to_try) - 1:
            errors.append(f"{model}: rate limited")
            time.sleep(_RATE_LIMIT_RETRY_SLEEP_SECONDS)
            continue

        if response.status_code >= 400:
            # M7: log full upstream error server-side; keep client-facing errors generic.
            logger.error(
                "OpenRouter %s returned %d: %s",
                model,
                response.status_code,
                response.text[:_ERROR_BODY_LOG_LIMIT],
            )
            errors.append(f"{model}: upstream error {response.status_code}")
            continue

        try:
            body = response.json()
        except json.JSONDecodeError as error:
            errors.append(f"{model}: invalid JSON response ({error})")
            continue

        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            errors.append(f"{model}: no choices in response")
            continue

        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        if not isinstance(message, dict):
            errors.append(f"{model}: missing message in response")
            continue

        content = _extract_content(message.get("content"))
        if not content:
            errors.append(f"{model}: empty content in response")
            continue

        return content

    raise OpenRouterError("OpenRouter call failed. " + " | ".join(errors))
