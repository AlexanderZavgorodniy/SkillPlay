"""Smoke-тест MVP: mock pipeline через TestClient."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["MOCK_AI"] = "1"

from fastapi.testclient import TestClient

from app.config import get_settings

get_settings.cache_clear()

from app.main import app  # noqa: E402


SAMPLE = (
    "Фотосинтез — процесс, при котором растения преобразуют свет, воду и углекислый газ "
    "в глюкозу и кислород. Хлорофилл поглощает свет. Световая фаза идёт в тилакоидах, "
    "темновая (цикл Кальвина) — в строме хлоропласта. Продукты световой фазы — ATP и NADPH."
)


def main() -> None:
    with TestClient(app) as client:
        r = client.get("/")
        assert r.status_code == 200, r.text
        r = client.get("/api/skills")
        assert r.status_code == 200
        assert len(r.json()["skills"]) >= 15

        r = client.post("/api/analyze", json={"title": "Фотосинтез", "text": SAMPLE})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["skills"], "ожидались навыки"
        assert data["recommended_templates"]

        g = client.post(
            "/api/generate",
            json={
                "material_id": data["material_id"],
                "analysis_id": data["analysis_id"],
                "template_id": "quiz",
                "question_count": 5,
            },
        )
        assert g.status_code == 200, g.text
        gj = g.json()
        assert gj["template_id"] == "quiz"
        assert gj["questions"]
        assert gj["payload"]["items"]

        page = client.get(f"/games/{gj['game_id']}")
        assert page.status_code == 200
        print("SMOKE OK", {"game_id": gj["game_id"], "skills": len(data["skills"])})


if __name__ == "__main__":
    main()
