from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

TemplateId = Literal["quiz", "matching", "flashcards"]


class SkillHit(BaseModel):
    id: str
    name: str
    confidence: float = Field(ge=0, le=1, default=0.7)
    rationale: str = ""
    evidence: str = ""


class QuestionItem(BaseModel):
    question: str
    answer: str
    skill_ids: list[str] = Field(default_factory=list)
    difficulty: Literal["easy", "medium", "hard"] = "medium"


class QuizOption(BaseModel):
    text: str
    is_correct: bool = False


class QuizItem(BaseModel):
    question: str
    options: list[QuizOption]
    skill_id: str
    explanation: str = ""


class QuizPayload(BaseModel):
    title: str
    items: list[QuizItem]


class MatchingPair(BaseModel):
    term: str
    definition: str
    skill_id: str


class MatchingPayload(BaseModel):
    title: str
    pairs: list[MatchingPair]


class FlashcardItem(BaseModel):
    front: str
    back: str
    skill_id: str


class FlashcardsPayload(BaseModel):
    title: str
    cards: list[FlashcardItem]


class AnalyzeRequest(BaseModel):
    title: str = "Без названия"
    text: str = ""


class AnalyzeResponse(BaseModel):
    material_id: int
    analysis_id: int
    skills: list[SkillHit]
    recommended_templates: list[str]


class GenerateRequest(BaseModel):
    material_id: int
    analysis_id: Optional[int] = None
    template_id: Optional[TemplateId] = None
    question_count: int = Field(default=8, ge=3, le=15)


class GenerateResponse(BaseModel):
    analysis_id: int
    game_id: int
    template_id: str
    skills: list[SkillHit]
    questions: list[QuestionItem]
    payload: dict[str, Any]


class GameUpdateRequest(BaseModel):
    title: Optional[str] = None
    payload_json: dict[str, Any]
