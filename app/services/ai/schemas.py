"""Схемы данных.

Две группы:
  1. *LLM-схемы (суффикс LLM) — то, что модель возвращает через Structured Outputs.
     Намеренно простые: без default-значений, без ограничений Field(...), без Optional —
     так их принимают и Gemini (response_schema), и OpenAI (strict json_schema).
  2. Публичный контракт: AIResponseSchema (то, что возвращает generate_ai_insights)
     и AnalyzeResponse (= AIResponseSchema + market_pulse; финальный ответ API).
"""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

RegionMode = Literal["local", "remote"]


# --------------------------------------------------------------------------- #
# Вход от data-инженера
# --------------------------------------------------------------------------- #
class SkillDemand(BaseModel):
    """Навык из БД: demand_percentage — в скольких % вакансий он встречается."""

    model_config = ConfigDict(extra="ignore")

    name: str
    demand_percentage: float = Field(ge=0, le=100)

    @model_validator(mode="before")
    @classmethod
    def _aliases(cls, v: Any) -> Any:
        """Терпимость к разным именам полей в SQL-слое."""
        if isinstance(v, dict):
            v = dict(v)
            if "name" not in v:
                for k in ("skill", "skill_name", "title"):
                    if k in v:
                        v["name"] = v[k]
                        break
            if "demand_percentage" not in v:
                for k in ("percentage", "demand", "share", "percent"):
                    if k in v:
                        v["demand_percentage"] = v[k]
                        break
        return v


# --------------------------------------------------------------------------- #
# LLM-схемы (Structured Outputs)
# --------------------------------------------------------------------------- #
class CoveredSkillLLM(BaseModel):
    skill: str          # точное имя навыка из списка рынка
    evidence: str       # дословная цитата из силлабуса (<= 15 слов)


class SyllabusAnalysisLLM(BaseModel):  # Блок 1 — Фича №1
    summary: str
    syllabus_topics: list[str]
    matched_topics: list[str]
    outdated_topics: list[str]
    covered_skills: list[CoveredSkillLLM]


class RoadmapStepLLM(BaseModel):  # Блок 2 + Блок 5 — Фичи №2, №5
    title: str
    description: str
    skills_covered: list[str]
    hours_to_learn: int
    resource_ids: list[str]


class RoadmapPlanLLM(BaseModel):
    steps: list[RoadmapStepLLM]
    region_advice: str


class BridgeProject(BaseModel):  # Блок 4 — Фича №4 (используется и как LLM-схема, и как публичная)
    title: str
    description: str
    architecture_idea: str
    tech_stack: list[str]
    tasks: list[str]
    uses_syllabus_topics: list[str]
    uses_blind_spots: list[str]


class ResumeBullet(BaseModel):  # Блок 6 — Фича №6
    original_topic: str
    hr_resume_bullet: str
    tools: list[str]
    metric_hint: str


class ResumeBulletsLLM(BaseModel):
    bullets: list[ResumeBullet]


# --------------------------------------------------------------------------- #
# Публичный контракт
# --------------------------------------------------------------------------- #
class Resource(BaseModel):
    title: str
    url: str
    language: str
    kind: str
    is_free: bool = True


class RoadmapStep(BaseModel):
    id: str
    title: str
    description: str
    skills_covered: list[str]
    hours_to_learn: int
    roi_boost: int  # в процентных пунктах; фронтенд просто суммирует отмеченные
    resources: list[Resource]


class AIResponseSchema(BaseModel):
    """Фичи №1, №2, №4, №5, №6."""

    language: Literal["ru", "kk", "en"]
    summary: str
    # Фича №1
    matched_topics: list[str]
    outdated_topics: list[str]
    blind_spots: list[str]
    # Фича №2
    base_match_score: int
    projected_match_score: int
    total_hours: int
    roadmap: list[RoadmapStep]
    # Фича №4
    bridge_project: Optional[BridgeProject] = None
    # Фича №5
    region_mode: RegionMode
    region_advice: str
    # Фича №6
    resume_bullets: list[ResumeBullet] = Field(default_factory=list)


# --- Фича №3 (данные data-инженера; форма согласована с Backend 2) ---------- #
class SalaryRange(BaseModel):
    min: int
    max: int


class MarketPulse(BaseModel):
    total_vacancies: int
    avg_salary_kzt: SalaryRange
    top_skills: list[SkillDemand]
    vacancy_links: list[str]


class AnalyzeResponse(AIResponseSchema):
    """Финальный JSON для фронтенда = ИИ-часть + «Пульс рынка»."""

    market_pulse: MarketPulse
