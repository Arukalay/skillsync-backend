"""Адаптер: AI Engine (пакет app/services/ai) -> контракт AnalyzeResponse из app/schemas.py.

main.py вызывает generate_ai_analysis(...) и получает готовый AnalyzeResponse
(ИИ-часть Backend 1 + market_pulse из БД). Схемы app/schemas.py не менялись.
"""
from __future__ import annotations

import logging
from urllib.parse import urlparse

from app.database.db_repository import fetch_ai_skills
from app.schemas import (
    AnalyzeResponse,
    BridgeProject,
    FreeResource,
    MarketPulse,
    ResumeBullet,
    RoadmapStep,
    SyllabusXRay,
)
from app.services.ai import AIEngineError, generate_ai_insights  # noqa: F401  (AIEngineError реэкспортируется)
from app.services.ai.i18n import t as _t
from app.services.ai.schemas import AIResponseSchema

logger = logging.getLogger("skillsync.ai")

_LANG_NAMES = {"ru": "Русский", "kk": "Қазақша", "en": "English"}


def _platform(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return (host[4:] if host.startswith("www.") else host) or "web"


def _fallback_bridge_project(ai: AIResponseSchema, market_pulse: MarketPulse) -> BridgeProject:
    """BridgeProject обязателен в вашей схеме. Если LLM не справился с Блоком 4,
    собираем проект из шаблона на 3 главных слепых зонах (ответ всё равно валиден)."""
    names = ai.blind_spots[:3] or [s.skill for s in market_pulse.top_skills[:3]]
    pad = (names * 3)[:3] if names else ["Git"] * 3
    joined = ", ".join(names)
    return BridgeProject(
        project_title=_t(ai.language, "project_title", skills=joined),
        concept_summary=_t(ai.language, "project_desc", skills=joined),
        bridged_academic_skills=ai.matched_topics[:3],
        new_market_skills=names,
        tech_stack=names,
        technical_specification=_t(ai.language, "project_tasks", s1=pad[0], s2=pad[1], s3=pad[2]),
        estimated_hours=30,
    )


def _to_analyze_response(
    ai: AIResponseSchema, market_pulse: MarketPulse, target_role: str, region_mode: str
) -> AnalyzeResponse:
    roadmap = [
        RoadmapStep(
            step_number=i,
            skill_name=", ".join(st.skills_covered),
            why_needed=st.description,
            hours_required=max(1, st.hours_to_learn),
            roi_boost=float(st.roi_boost),
            free_resources=[
                FreeResource(
                    title=r.title,
                    platform=_platform(r.url),
                    url=r.url,
                    language=_LANG_NAMES.get(r.language, r.language),
                )
                for r in st.resources
            ],
        )
        for i, st in enumerate(ai.roadmap, 1)
    ]

    bp = ai.bridge_project
    if bp is not None:
        bridge = BridgeProject(
            project_title=bp.title,
            concept_summary=f"{bp.description} {bp.architecture_idea}".strip(),
            bridged_academic_skills=bp.uses_syllabus_topics,
            new_market_skills=bp.uses_blind_spots,
            tech_stack=bp.tech_stack,
            technical_specification=bp.tasks,
            # оценка по числу задач, в пределах 20–40 ч (по ТЗ проект «на 20–40 часов»)
            estimated_hours=max(20, min(40, 5 * len(bp.tasks))),
        )
    else:
        logger.warning("bridge_project отсутствует в ответе AI — использован шаблонный фолбэк")
        bridge = _fallback_bridge_project(ai, market_pulse)

    return AnalyzeResponse(
        target_role=target_role,
        region_mode=region_mode,  # type: ignore[arg-type]
        base_match_score=float(ai.base_match_score),
        potential_match_score=float(ai.projected_match_score),
        total_roadmap_hours=ai.total_hours,
        syllabus_xray=SyllabusXRay(
            matched_topics=ai.matched_topics,
            outdated_topics=ai.outdated_topics,
            blind_spots=ai.blind_spots,
        ),
        roi_roadmap=roadmap,
        market_pulse=market_pulse,
        bridge_project=bridge,
        resume_bullets=[
            ResumeBullet(
                academic_activity=b.original_topic,
                xyz_bullet=b.hr_resume_bullet,
                highlighted_keywords=b.tools,
            )
            for b in ai.resume_bullets
        ],
    )


async def generate_ai_analysis(
    syllabus_text: str,
    market_pulse: MarketPulse,
    target_role: str,
    region_mode: str,
) -> AnalyzeResponse:
    """Фичи 1, 2, 4, 5, 6 — через AI Engine; фича 3 (market_pulse) берётся из БД как есть.

    Роль и навыки берутся из данных data-инженера: role_key — это роль, которую реально
    нашёл репозиторий (market_pulse.target_role), а не сырой ввод пользователя."""
    role_key = market_pulse.target_role
    try:
        skill_models = await fetch_ai_skills(role_key, region_mode)  # топ-20 для сравнения с силлабусом
    except Exception as exc:  # noqa: BLE001
        logger.warning("fetch_ai_skills не сработал (%s) — используем top_skills из MarketPulse", exc)
        skill_models = []
    if not skill_models:
        skill_models = market_pulse.top_skills

    # SkillDemand вашей схемы использует поле `skill` — движок понимает этот алиас.
    skills = [s.model_dump() for s in skill_models]
    ai = await generate_ai_insights(
        syllabus_text,
        skills,
        region_mode,
        target_role=role_key.replace("_", " "),
    )
    return _to_analyze_response(ai, market_pulse, role_key, region_mode)