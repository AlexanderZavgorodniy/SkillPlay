"""Фиксированный словарь навыков и матрица шаблон ↔ навык."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    description: str
    templates: tuple[str, ...]


SKILLS: dict[str, Skill] = {
    "remember_facts": Skill(
        "remember_facts",
        "Запоминание фактов",
        "Воспроизведение дат, имён, определений, формул.",
        ("quiz", "flashcards"),
    ),
    "remember_terms": Skill(
        "remember_terms",
        "Знание терминов",
        "Сопоставление термина и определения.",
        ("matching", "flashcards", "quiz"),
    ),
    "understand_concepts": Skill(
        "understand_concepts",
        "Понимание понятий",
        "Объяснение своими словами, выбор верной интерпретации.",
        ("quiz", "flashcards"),
    ),
    "understand_causes": Skill(
        "understand_causes",
        "Понимание причинно-следственных связей",
        "Связь причины и следствия, этапов процесса.",
        ("quiz", "matching"),
    ),
    "apply_rules": Skill(
        "apply_rules",
        "Применение правил",
        "Использование правила/формулы в типовой ситуации.",
        ("quiz",),
    ),
    "apply_procedure": Skill(
        "apply_procedure",
        "Применение процедуры",
        "Последовательность шагов решения задачи.",
        ("quiz", "matching"),
    ),
    "analyze_parts": Skill(
        "analyze_parts",
        "Анализ структуры",
        "Выделение частей, ролей элементов в системе.",
        ("quiz", "matching"),
    ),
    "analyze_compare": Skill(
        "analyze_compare",
        "Сравнение и различение",
        "Сходства и различия объектов/понятий.",
        ("matching", "quiz"),
    ),
    "classify": Skill(
        "classify",
        "Классификация",
        "Отнесение объекта к категории.",
        ("quiz", "matching"),
    ),
    "interpret_data": Skill(
        "interpret_data",
        "Интерпретация данных",
        "Чтение таблиц, примеров, коротких кейсов.",
        ("quiz",),
    ),
    "evaluate_claims": Skill(
        "evaluate_claims",
        "Оценка утверждений",
        "Выбор наиболее обоснованного тезиса.",
        ("quiz",),
    ),
    "summarize": Skill(
        "summarize",
        "Краткое изложение",
        "Выделение главной мысли фрагмента.",
        ("flashcards", "quiz"),
    ),
    "sequence": Skill(
        "sequence",
        "Упорядочивание",
        "Правильный порядок событий или шагов.",
        ("matching", "quiz"),
    ),
    "translate_forms": Skill(
        "translate_forms",
        "Перевод форм представления",
        "Текст ↔ формула/схема/пример.",
        ("flashcards", "matching"),
    ),
    "problem_solve": Skill(
        "problem_solve",
        "Решение учебной задачи",
        "Выбор верного хода решения по условию.",
        ("quiz",),
    ),
    "recall_examples": Skill(
        "recall_examples",
        "Примеры и контрпримеры",
        "Подбор примера к правилу или понятию.",
        ("matching", "quiz", "flashcards"),
    ),
    "domain_vocabulary": Skill(
        "domain_vocabulary",
        "Предметная лексика",
        "Базовый словарь темы.",
        ("flashcards", "matching", "quiz"),
    ),
    "key_ideas": Skill(
        "key_ideas",
        "Ключевые идеи темы",
        "Главные тезисы учебного фрагмента.",
        ("flashcards", "quiz"),
    ),
    "misconceptions": Skill(
        "misconceptions",
        "Типичные ошибки",
        "Распознавание распространённых заблуждений.",
        ("quiz",),
    ),
    "transfer": Skill(
        "transfer",
        "Перенос знания",
        "Применение знания в новом контексте.",
        ("quiz",),
    ),
}


def skill_catalog_for_prompt() -> str:
    lines = []
    for skill in SKILLS.values():
        templates = ", ".join(skill.templates)
        lines.append(
            f"- {skill.id}: {skill.name}. {skill.description} Шаблоны: [{templates}]"
        )
    return "\n".join(lines)


def valid_skill_ids() -> set[str]:
    return set(SKILLS.keys())


def templates_for_skills(skill_ids: list[str]) -> list[str]:
    scores: dict[str, int] = {"quiz": 0, "matching": 0, "flashcards": 0}
    for sid in skill_ids:
        skill = SKILLS.get(sid)
        if not skill:
            continue
        for t in skill.templates:
            scores[t] = scores.get(t, 0) + 1
    ranked = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return [t for t, score in ranked if score > 0] or ["quiz"]


def recommend_template(skill_ids: list[str]) -> str:
    return templates_for_skills(skill_ids)[0]


def _safe_confidence(value: object, default: float = 0.7) -> float:
    try:
        if value is None or value == "":
            return default
        conf = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, conf))


def filter_known_skills(raw_skills: list[dict]) -> list[dict]:
    result = []
    seen = set()
    for item in raw_skills:
        sid = str(item.get("id", "")).strip()
        if sid not in SKILLS or sid in seen:
            continue
        seen.add(sid)
        skill = SKILLS[sid]
        result.append(
            {
                "id": sid,
                "name": skill.name,
                "confidence": _safe_confidence(item.get("confidence")),
                "rationale": str(item.get("rationale") or ""),
                "evidence": str(item.get("evidence") or ""),
            }
        )
    return result
