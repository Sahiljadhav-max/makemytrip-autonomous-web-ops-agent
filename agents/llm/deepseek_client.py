import json
import os
from typing import Type, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from agents import config  # ensures .env is loaded automatically

T = TypeVar("T", bound=BaseModel)

DEEPSEEK_API_URL = "https://api.deepseek.com/chat/completions"


def _api_key() -> str:
    return os.getenv("DEEPSEEK_API_KEY", "").strip()


def _model_name() -> str:
    return os.getenv("DEEPSEEK_MODEL", "deepseek-chat").strip()


def call_deepseek_structured(
    system_prompt: str,
    user_payload: dict,
    schema_cls: Type[T],
    max_retries: int = 2,
    timeout: float = 30.0,
) -> dict:
    """Call DeepSeek with JSON mode and validate against a Pydantic schema.

    Never raises unhandled exceptions — returns either:
      {"ok": True, "data": <Pydantic instance>, "raw": <dict>}
    or:
      {"ok": False, "error_type": <str>, "detail": <str>}
    """
    api_key = _api_key()
    if not api_key:
        return {
            "ok": False,
            "error_type": "missing_api_key",
            "detail": "DEEPSEEK_API_KEY is not set in environment or .env",
        }

    schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
    full_system = (
        f"{system_prompt}\n\n"
        "CRITICAL OUTPUT RULES:\n"
        "1. Respond ONLY with a valid json object.\n"
        "2. Strictly follow this JSON Schema:\n"
        f"{schema_json}"
    )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": _model_name(),
        "messages": [
            {"role": "system", "content": full_system},
            {"role": "user", "content": json.dumps(user_payload, default=str)},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "max_tokens": 2048,
    }

    last_error = "unknown error"
    for attempt in range(max_retries + 1):
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(DEEPSEEK_API_URL, headers=headers, json=body)

            if resp.status_code != 200:
                last_error = f"HTTP {resp.status_code}: {resp.text[:300]}"
                continue

            payload = resp.json()
            choice = payload["choices"][0]
            if choice.get("finish_reason") == "length":
                last_error = "DeepSeek output hit max_tokens limit (truncated JSON)"
                continue

            raw_text = (choice.get("message", {}).get("content") or "").strip()
            if not raw_text:
                last_error = "DeepSeek returned empty content"
                continue

            validated = schema_cls.model_validate_json(raw_text)
            return {"ok": True, "data": validated, "raw": validated.model_dump()}

        except ValidationError as ve:
            last_error = f"Schema validation failed: {ve}"
        except httpx.TimeoutException:
            last_error = f"DeepSeek API request timed out after {timeout}s"
        except Exception as exc:
            last_error = f"Unexpected DeepSeek error: {exc}"

    return {
        "ok": False,
        "error_type": "ai_model_error",
        "detail": f"Failed after {max_retries + 1} attempts ({last_error})",
    }