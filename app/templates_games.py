"""Описания и JSON-схемы шаблонов игр для промптов и валидации."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.schemas import FlashcardsPayload, MatchingPayload, QuizPayload

GAME_TEMPLATES: dict[str, dict[str, Any]] = {
    "quiz": {
        "id": "quiz",
        "name": "Квиз",
        "description": "Вопросы с 4 вариантами ответа и одним правильным.",
        "schema_hint": {
            "title": "строка",
            "items": [
                {
                    "question": "строка",
                    "options": [
                        {"text": "строка", "is_correct": True},
                        {"text": "строка", "is_correct": False},
                        {"text": "строка", "is_correct": False},
                        {"text": "строка", "is_correct": False},
                    ],
                    "skill_id": "id_навыка_из_словаря",
                    "explanation": "кратко почему ответ верный",
                }
            ],
        },
    },
    "matching": {
        "id": "matching",
        "name": "Пары",
        "description": "Сопоставление термин — определение.",
        "schema_hint": {
            "title": "строка",
            "pairs": [
                {
                    "term": "термин",
                    "definition": "определение",
                    "skill_id": "id_навыка_из_словаря",
                }
            ],
        },
    },
    "flashcards": {
        "id": "flashcards",
        "name": "Карточки",
        "description": "Карточки: лицевая и оборотная сторона.",
        "schema_hint": {
            "title": "строка",
            "cards": [
                {
                    "front": "вопрос или термин",
                    "back": "ответ или определение",
                    "skill_id": "id_навыка_из_словаря",
                }
            ],
        },
    },
}


def validate_payload(template_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    validators = {
        "quiz": QuizPayload,
        "matching": MatchingPayload,
        "flashcards": FlashcardsPayload,
    }
    model = validators.get(template_id)
    if model is None:
        raise ValueError(f"Неизвестный шаблон: {template_id}")
    try:
        return model.model_validate(payload).model_dump()
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc


def template_prompt_block(template_id: str) -> str:
    meta = GAME_TEMPLATES[template_id]
    import json

    return (
        f"Шаблон: {meta['id']} ({meta['name']}). {meta['description']}\n"
        f"Верни JSON строго этой формы:\n{json.dumps(meta['schema_hint'], ensure_ascii=False, indent=2)}"
    )
