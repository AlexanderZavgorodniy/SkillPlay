from __future__ import annotations

import json
from typing import Any, Optional

from app.config import get_settings
from app.services.deepseek import chat_json
from app.skills import (
    SKILLS,
    filter_known_skills,
    recommend_template,
    skill_catalog_for_prompt,
    templates_for_skills,
)
from app.templates_games import GAME_TEMPLATES, template_prompt_block, validate_payload


def analyze_skills(material_text: str) -> list[dict[str, Any]]:
    if get_settings().mock_ai:
        return _mock_skills(material_text)

    system = (
        "Ты методист образовательной платформы. "
        "Выбирай навыки ТОЛЬКО из предоставленного словаря. "
        "Отвечай строго JSON-объектом."
    )
    user = (
        "Определи 3–8 навыков, которые можно формировать этим материалом.\n"
        "Для каждого навыка укажи: id, confidence (0..1), rationale, evidence "
        "(короткая цитата из текста).\n"
        "Формат: {\"skills\": [{\"id\": \"...\", \"confidence\": 0.8, "
        "\"rationale\": \"...\", \"evidence\": \"...\"}]}\n\n"
        f"Словарь навыков:\n{skill_catalog_for_prompt()}\n\n"
        f"Материал:\n{material_text}"
    )
    data = chat_json(system, user)
    skills = filter_known_skills(list(data.get("skills") or []))
    if not skills:
        skills = _fallback_skills()
    return skills


def generate_questions(
    material_text: str,
    skills: list[dict[str, Any]],
    count: int = 8,
) -> list[dict[str, Any]]:
    if get_settings().mock_ai:
        return _mock_questions(skills, count)

    skill_ids = [s["id"] for s in skills]
    system = (
        "Ты составляешь учебные вопросы строго по материалу. "
        "Не выдумывай факты вне текста. Ответ — JSON."
    )
    user = (
        f"Сгенерируй {count} вопросов по материалу.\n"
        "Формат: {\"questions\": [{\"question\": \"...\", \"answer\": \"...\", "
        "\"skill_ids\": [\"id\"], \"difficulty\": \"easy|medium|hard\"}]}\n"
        f"Используй skill_ids только из: {skill_ids}\n\n"
        f"Материал:\n{material_text}"
    )
    data = chat_json(system, user, temperature=0.4)
    questions = []
    known = set(skill_ids) | set(SKILLS.keys())
    for item in data.get("questions") or []:
        q = str(item.get("question", "")).strip()
        a = str(item.get("answer", "")).strip()
        if not q or not a:
            continue
        sids = [sid for sid in item.get("skill_ids") or [] if sid in known]
        if not sids and skill_ids:
            sids = [skill_ids[0]]
        difficulty = item.get("difficulty", "medium")
        if difficulty not in {"easy", "medium", "hard"}:
            difficulty = "medium"
        questions.append(
            {
                "question": q,
                "answer": a,
                "skill_ids": sids,
                "difficulty": difficulty,
            }
        )
    return questions[:count] or _mock_questions(skills, count)


def fill_template(
    material_text: str,
    skills: list[dict[str, Any]],
    questions: list[dict[str, Any]],
    template_id: Optional[str] = None,
) -> tuple[str, dict[str, Any]]:
    skill_ids = [s["id"] for s in skills]
    allowed = templates_for_skills(skill_ids)
    chosen = template_id if template_id in GAME_TEMPLATES else None
    if chosen is None:
        chosen = recommend_template(skill_ids)
    if chosen not in allowed:
        # ручной выбор шаблона разрешаем, даже если матрица мягко не рекомендует
        if template_id in GAME_TEMPLATES:
            chosen = template_id
        else:
            chosen = allowed[0]

    if get_settings().mock_ai:
        return chosen, _mock_payload(chosen, skills, questions)

    system = (
        "Ты заполняешь шаблон учебной игры. "
        "Используй только факты из материала и указанные навыки. "
        "Ответ — один JSON-объект без пояснений."
    )
    user = (
        f"{template_prompt_block(chosen)}\n\n"
        f"Доступные навыки: {json.dumps(skills, ensure_ascii=False)}\n"
        f"Заготовки вопросов: {json.dumps(questions, ensure_ascii=False)}\n\n"
        f"Материал:\n{material_text}\n\n"
        "Сделай 5–10 элементов контента. Каждый элемент должен иметь skill_id из списка."
    )
    data = chat_json(system, user, temperature=0.35)
    try:
        payload = validate_payload(chosen, data)
    except ValueError:
        payload = _mock_payload(chosen, skills, questions)
    return chosen, payload


def run_full_pipeline(
    material_text: str,
    *,
    template_id: Optional[str] = None,
    question_count: int = 8,
) -> dict[str, Any]:
    skills = analyze_skills(material_text)
    questions = generate_questions(material_text, skills, count=question_count)
    chosen, payload = fill_template(material_text, skills, questions, template_id)
    return {
        "skills": skills,
        "questions": questions,
        "recommended_templates": templates_for_skills([s["id"] for s in skills]),
        "template_id": chosen,
        "payload": payload,
    }


def _fallback_skills() -> list[dict[str, Any]]:
    return [
        {
            "id": "key_ideas",
            "name": SKILLS["key_ideas"].name,
            "confidence": 0.55,
            "rationale": "Базовый навык для любого учебного текста.",
            "evidence": "",
        },
        {
            "id": "domain_vocabulary",
            "name": SKILLS["domain_vocabulary"].name,
            "confidence": 0.5,
            "rationale": "В материале есть предметные понятия.",
            "evidence": "",
        },
    ]


def _mock_skills(material_text: str) -> list[dict[str, Any]]:
    snippet = material_text[:120].replace("\n", " ")
    return [
        {
            "id": "remember_terms",
            "name": SKILLS["remember_terms"].name,
            "confidence": 0.82,
            "rationale": "В тексте встречаются определения и ключевые слова.",
            "evidence": snippet,
        },
        {
            "id": "key_ideas",
            "name": SKILLS["key_ideas"].name,
            "confidence": 0.78,
            "rationale": "Можно выделить главные тезисы темы.",
            "evidence": snippet,
        },
        {
            "id": "understand_concepts",
            "name": SKILLS["understand_concepts"].name,
            "confidence": 0.7,
            "rationale": "Материал подходит для проверки понимания.",
            "evidence": snippet,
        },
    ]


def _mock_questions(skills: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    skill_ids = [s["id"] for s in skills] or ["key_ideas"]
    out = []
    for i in range(count):
        sid = skill_ids[i % len(skill_ids)]
        out.append(
            {
                "question": f"Вопрос {i + 1}: что является ключевым тезисом фрагмента?",
                "answer": f"Краткий ответ по теме (mock) #{i + 1}",
                "skill_ids": [sid],
                "difficulty": ["easy", "medium", "hard"][i % 3],
            }
        )
    return out


def _mock_payload(
    template_id: str,
    skills: list[dict[str, Any]],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    skill_id = skills[0]["id"] if skills else "key_ideas"
    if template_id == "matching":
        pairs = []
        for i, q in enumerate(questions[:6] or [{"question": "Термин", "answer": "Определение"}]):
            pairs.append(
                {
                    "term": q["question"][:80],
                    "definition": q["answer"][:160],
                    "skill_id": (q.get("skill_ids") or [skill_id])[0],
                }
            )
        return validate_payload("matching", {"title": "Пары по материалу (mock)", "pairs": pairs})

    if template_id == "flashcards":
        cards = []
        for q in questions[:8] or [{"question": "Лицо", "answer": "Оборот"}]:
            cards.append(
                {
                    "front": q["question"][:120],
                    "back": q["answer"][:200],
                    "skill_id": (q.get("skill_ids") or [skill_id])[0],
                }
            )
        return validate_payload(
            "flashcards", {"title": "Карточки по материалу (mock)", "cards": cards}
        )

    items = []
    for i, q in enumerate(questions[:8] or [{"question": "Вопрос?", "answer": "Ответ"}]):
        correct = q["answer"][:80]
        items.append(
            {
                "question": q["question"][:200],
                "options": [
                    {"text": correct, "is_correct": True},
                    {"text": f"Отвлекающий вариант A{i + 1}", "is_correct": False},
                    {"text": f"Отвлекающий вариант B{i + 1}", "is_correct": False},
                    {"text": f"Отвлекающий вариант C{i + 1}", "is_correct": False},
                ],
                "skill_id": (q.get("skill_ids") or [skill_id])[0],
                "explanation": "Сформировано в mock-режиме.",
            }
        )
    return validate_payload("quiz", {"title": "Квиз по материалу (mock)", "items": items})
