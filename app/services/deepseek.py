from __future__ import annotations

import json
import re
from typing import Any, Optional

from openai import OpenAI

from app.config import get_settings


class DeepSeekError(RuntimeError):
    pass


def _client() -> OpenAI:
    settings = get_settings()
    if not settings.deepseek_api_key and not settings.mock_ai:
        raise DeepSeekError("Не задан DEEPSEEK_API_KEY в .env")
    return OpenAI(
        api_key=settings.deepseek_api_key or "mock",
        base_url=settings.deepseek_base_url,
    )


def chat_json(system: str, user: str, *, temperature: float = 0.2) -> dict[str, Any]:
    settings = get_settings()
    if settings.mock_ai:
        raise DeepSeekError("MOCK_AI активен — вызывайте mock-функции pipeline")

    client = _client()
    last_error: Optional[Exception] = None
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    for _ in range(2):
        try:
            response = client.chat.completions.create(
                model=settings.deepseek_model,
                messages=messages,
                temperature=temperature,
                response_format={"type": "json_object"},
            )
            content = response.choices[0].message.content or ""
            return parse_json_object(content)
        except Exception as exc:  # noqa: BLE001 — одна retry на любом сбое парсинга/сети
            last_error = exc
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "Предыдущий ответ был невалидным JSON. "
                        "Верни ТОЛЬКО один JSON-объект без markdown."
                    ),
                }
            )
    raise DeepSeekError(f"Не удалось получить JSON от DeepSeek: {last_error}")


def parse_json_object(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if not match:
            raise
        data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("Ожидался JSON-объект")
    return data
