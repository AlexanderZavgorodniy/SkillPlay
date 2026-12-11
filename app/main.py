from __future__ import annotations

import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.config import BASE_DIR
from app.db import get_db, init_db, new_public_token
from app.models import Analysis, Game, Material
from app.schemas import AnalyzeRequest, GenerateRequest, GameUpdateRequest
from app.services.extract import extract_text_from_bytes, normalize_material_text
from app.services.pipeline import analyze_skills, generate_questions, fill_template, run_full_pipeline
from app.skills import SKILLS, templates_for_skills
from app.templates_games import GAME_TEMPLATES, validate_payload

APP_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(_: FastAPI):
    (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
    (BASE_DIR / "uploads").mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(title="Game Templates + DeepSeek MVP", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


def _save_material(
    db: Session,
    *,
    title: str,
    content: str,
    source_name: Optional[str] = None,
) -> Material:
    content = normalize_material_text(content)
    if len(content) < 40:
        raise HTTPException(status_code=400, detail="Слишком короткий материал (минимум ~40 символов).")
    material = Material(title=title or "Без названия", content=content, source_name=source_name)
    db.add(material)
    db.commit()
    db.refresh(material)
    return material


def _create_analysis(db: Session, material: Material, skills: list[dict]) -> Analysis:
    recommended = templates_for_skills([s["id"] for s in skills])
    analysis = Analysis(
        material_id=material.id,
        skills_json=skills,
        questions_json=[],
        recommended_template=recommended[0] if recommended else "quiz",
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def _create_game(
    db: Session,
    *,
    material: Material,
    analysis: Optional[Analysis],
    template_id: str,
    payload: dict,
    title: Optional[str] = None,
) -> Game:
    game = Game(
        material_id=material.id,
        analysis_id=analysis.id if analysis else None,
        template_id=template_id,
        title=title
        or payload.get("title")
        or f"{GAME_TEMPLATES.get(template_id, {}).get('name', template_id)}: {material.title}",
        public_token=new_public_token(),
        payload_json=payload,
    )
    db.add(game)
    db.commit()
    db.refresh(game)
    return game


def _play_url(request: Request, token: str) -> str:
    return str(request.base_url).rstrip("/") + f"/play/{token}"


@app.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    games = db.query(Game).order_by(Game.id.desc()).limit(20).all()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "games": games,
            "templates_meta": list(GAME_TEMPLATES.values()),
            "skills_count": len(SKILLS),
        },
    )


@app.post("/analyze", response_class=HTMLResponse)
async def analyze_form(
    request: Request,
    title: str = Form("Без названия"),
    text: str = Form(""),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    source_name = None
    content = (text or "").strip()
    try:
        if file is not None and (file.filename or "").strip():
            data = await file.read()
            source_name = file.filename
            content = extract_text_from_bytes(file.filename, data)
            if not title or title == "Без названия":
                title = Path(file.filename).stem

        material = _save_material(db, title=title, content=content, source_name=source_name)
        skills = analyze_skills(material.content)
        analysis = _create_analysis(db, material, skills)
        recommended = templates_for_skills([s["id"] for s in skills])
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001 — показать ошибку в UI вместо голого 500
        raise HTTPException(status_code=500, detail=f"Ошибка анализа: {exc}") from exc

    return templates.TemplateResponse(
        request=request,
        name="analyze.html",
        context={
            "material": material,
            "analysis": analysis,
            "skills": skills,
            "recommended": recommended,
            "templates_meta": list(GAME_TEMPLATES.values()),
        },
    )


@app.post("/generate", response_class=HTMLResponse)
async def generate_form(
    request: Request,
    material_id: int = Form(...),
    analysis_id: int = Form(...),
    template_id: str = Form(""),
    question_count: int = Form(8),
    db: Session = Depends(get_db),
):
    material = db.get(Material, material_id)
    analysis = db.get(Analysis, analysis_id)
    if not material or not analysis:
        raise HTTPException(status_code=404, detail="Материал или анализ не найден")

    skills = analysis.skills_json or []
    questions = generate_questions(material.content, skills, count=int(question_count))
    chosen, payload = fill_template(
        material.content,
        skills,
        questions,
        template_id=template_id or None,
    )
    analysis.questions_json = questions
    analysis.recommended_template = chosen
    game = _create_game(
        db,
        material=material,
        analysis=analysis,
        template_id=chosen,
        payload=payload,
    )
    return RedirectResponse(url=f"/games/{game.id}", status_code=303)


@app.get("/games/{game_id}", response_class=HTMLResponse)
def game_page(request: Request, game_id: int, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    if not game.public_token:
        game.public_token = new_public_token()
        db.commit()
        db.refresh(game)
    analysis = db.get(Analysis, game.analysis_id) if game.analysis_id else None
    material = db.get(Material, game.material_id)
    return templates.TemplateResponse(
        request=request,
        name="game.html",
        context={
            "game": game,
            "material": material,
            "analysis": analysis,
            "payload_pretty": json.dumps(game.payload_json, ensure_ascii=False, indent=2),
            "template_meta": GAME_TEMPLATES.get(game.template_id, {}),
            "play_url": _play_url(request, game.public_token),
        },
    )


@app.get("/play/{token}", response_class=HTMLResponse)
def play_game(request: Request, token: str, db: Session = Depends(get_db)):
    game = db.query(Game).filter(Game.public_token == token).first()
    if not game:
        raise HTTPException(status_code=404, detail="Игра не найдена или ссылка недействительна")
    return templates.TemplateResponse(
        request=request,
        name="play.html",
        context={
            "game": game,
            "template_meta": GAME_TEMPLATES.get(game.template_id, {}),
        },
    )


@app.post("/games/{game_id}")
async def game_save(
    game_id: int,
    title: str = Form(...),
    payload_text: str = Form(...),
    db: Session = Depends(get_db),
):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    try:
        raw = json.loads(payload_text)
        payload = validate_payload(game.template_id, raw)
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=f"Невалидный JSON шаблона: {exc}") from exc
    game.title = title
    game.payload_json = payload
    db.commit()
    return RedirectResponse(url=f"/games/{game.id}", status_code=303)


@app.get("/api/skills")
def api_skills():
    return {
        "skills": [
            {
                "id": s.id,
                "name": s.name,
                "description": s.description,
                "templates": list(s.templates),
            }
            for s in SKILLS.values()
        ]
    }


@app.post("/api/analyze")
def api_analyze(body: AnalyzeRequest, db: Session = Depends(get_db)):
    material = _save_material(db, title=body.title, content=body.text)
    skills = analyze_skills(material.content)
    analysis = _create_analysis(db, material, skills)
    return {
        "material_id": material.id,
        "analysis_id": analysis.id,
        "skills": skills,
        "recommended_templates": templates_for_skills([s["id"] for s in skills]),
    }


@app.post("/api/generate")
def api_generate(request: Request, body: GenerateRequest, db: Session = Depends(get_db)):
    material = db.get(Material, body.material_id)
    if not material:
        raise HTTPException(status_code=404, detail="Материал не найден")

    if body.analysis_id:
        analysis = db.get(Analysis, body.analysis_id)
        if not analysis:
            raise HTTPException(status_code=404, detail="Анализ не найден")
        skills = analysis.skills_json or []
    else:
        skills = analyze_skills(material.content)
        analysis = _create_analysis(db, material, skills)

    questions = generate_questions(material.content, skills, count=body.question_count)
    chosen, payload = fill_template(
        material.content,
        skills,
        questions,
        template_id=body.template_id,
    )
    analysis.questions_json = questions
    analysis.recommended_template = chosen
    game = _create_game(
        db,
        material=material,
        analysis=analysis,
        template_id=chosen,
        payload=payload,
    )
    return {
        "analysis_id": analysis.id,
        "game_id": game.id,
        "template_id": chosen,
        "public_token": game.public_token,
        "play_url": _play_url(request, game.public_token),
        "skills": skills,
        "questions": questions,
        "payload": payload,
    }


@app.put("/api/games/{game_id}")
def api_game_update(game_id: int, body: GameUpdateRequest, db: Session = Depends(get_db)):
    game = db.get(Game, game_id)
    if not game:
        raise HTTPException(status_code=404, detail="Игра не найдена")
    try:
        payload = validate_payload(game.template_id, body.payload_json)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if body.title:
        game.title = body.title
    game.payload_json = payload
    db.commit()
    db.refresh(game)
    return {"id": game.id, "title": game.title, "template_id": game.template_id, "payload": game.payload_json}


@app.post("/api/pipeline")
def api_pipeline(
    request: Request,
    title: str = Form("Без названия"),
    text: str = Form(""),
    template_id: str = Form(""),
    question_count: int = Form(8),
    db: Session = Depends(get_db),
):
    material = _save_material(db, title=title, content=text)
    result = run_full_pipeline(
        material.content,
        template_id=template_id or None,
        question_count=int(question_count),
    )
    analysis = Analysis(
        material_id=material.id,
        skills_json=result["skills"],
        questions_json=result["questions"],
        recommended_template=result["template_id"],
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    game = _create_game(
        db,
        material=material,
        analysis=analysis,
        template_id=result["template_id"],
        payload=result["payload"],
        title=result["payload"].get("title") or material.title,
    )
    return {
        "material_id": material.id,
        "analysis_id": analysis.id,
        "game_id": game.id,
        "public_token": game.public_token,
        "play_url": _play_url(request, game.public_token),
        **result,
    }
