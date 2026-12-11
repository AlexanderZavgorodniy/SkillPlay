"""Короткий live-тест DeepSeek (analyze + generate quiz)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import get_settings
from app.services.pipeline import analyze_skills, fill_template, generate_questions

SAMPLE = (
    "Фотосинтез — процесс, при котором растения преобразуют свет, воду и углекислый газ "
    "в глюкозу и кислород. Хлорофилл поглощает свет. Световая фаза идёт в тилакоидах, "
    "темновая (цикл Кальвина) — в строме хлоропласта. Продукты световой фазы — ATP и NADPH."
)


def main() -> None:
    settings = get_settings()
    assert not settings.mock_ai, "MOCK_AI должен быть выключен"
    assert settings.deepseek_api_key, "Нет DEEPSEEK_API_KEY"
    print("model:", settings.deepseek_model)
    skills = analyze_skills(SAMPLE)
    print("skills:", [(s["id"], round(s["confidence"], 2)) for s in skills])
    questions = generate_questions(SAMPLE, skills, count=4)
    print("questions:", len(questions))
    template_id, payload = fill_template(SAMPLE, skills, questions, template_id="quiz")
    print("template:", template_id, "items:", len(payload.get("items", [])))
    print("LIVE OK")


if __name__ == "__main__":
    main()
