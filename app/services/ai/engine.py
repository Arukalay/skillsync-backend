"""generate_ai_insights — главная функция Backend 1.

Пайплайн (2 стадии, внутри стадий вызовы идут параллельно):

  Стадия 1:  [Блок 1: рентген силлабуса]  ||  [Блок 6: резюме XYZ]
                       |
  Постобработка: проверка цитат-доказательств -> covered / blind_spots
                       |
  Стадия 2:  [Блок 2+5: роадмап + регион]  ||  [Блок 4: пет-проект]
                       |
  Детерминированный ROI (roi.py) + сборка AIResponseSchema

Критичные фичи (№1, №2, №5) при сбое поднимают AIEngineError.
Фичи №4 и №6 деградируют мягко (None / пустой список), чтобы демо не падало целиком.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from typing import Any, Iterable, Optional

from .config import Settings, get_settings
from .i18n import t
from .language import detect_language
from .llm import LLMClient, get_client
from .prompts import block_1, block_2_5, block_4, block_6
from .resources import ResourceCatalog
from .roi import RawStep, SkillIndex, compute_roi, norm
from .schemas import (
    AIResponseSchema,
    BridgeProject,
    Resource,
    ResumeBullet,
    ResumeBulletsLLM,
    RoadmapPlanLLM,
    RoadmapStep,
    SkillDemand,
    SyllabusAnalysisLLM,
)

log = logging.getLogger("ai_engine")

MAX_SKILLS = 25
MAX_BLIND_SPOTS_IN_RESPONSE = 10
MAX_RESUME_BULLETS = 6


class AIEngineError(RuntimeError):
    """Критичный сбой AI-части (после всех ретраев)."""


# --------------------------------------------------------------------------- #
# Подготовка входа
# --------------------------------------------------------------------------- #
def prepare_syllabus(text: str, max_chars: int) -> str:
    """Схлопывает пробелы; слишком длинный текст режет, оставляя начало и конец."""
    text = re.sub(r"[ \t\u00a0]+", " ", text or "")
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) <= max_chars:
        return text
    head = int(max_chars * 0.7)
    tail = max_chars - head
    return text[:head] + "\n[...]\n" + text[-tail:]


def coerce_skills(raw: Iterable[Any]) -> list[SkillDemand]:
    """Принимает SkillDemand / dict / объект с атрибутами. Дубликаты убирает,
    сортирует по спросу, обрезает до MAX_SKILLS."""
    seen: dict[str, SkillDemand] = {}
    for item in raw or []:
        if isinstance(item, SkillDemand):
            sd = item
        elif isinstance(item, dict):
            sd = SkillDemand.model_validate(item)
        else:
            sd = SkillDemand.model_validate(
                {k: getattr(item, k) for k in ("name", "skill", "skill_name", "demand_percentage",
                                                "percentage", "demand") if hasattr(item, k)}
            )
        key = norm(sd.name)
        if key and (key not in seen or sd.demand_percentage > seen[key].demand_percentage):
            seen[key] = sd
    out = sorted(seen.values(), key=lambda s: s.demand_percentage, reverse=True)
    return out[:MAX_SKILLS]


def _evidence_ok(evidence: str, text_tokens: set[str]) -> bool:
    """Цитата считается подтверждённой, если >= 80% её слов есть в силлабусе."""
    toks = re.findall(r"\w+", evidence.lower())
    if not toks:
        return False
    hit = sum(1 for tk in toks if tk in text_tokens)
    return hit / len(toks) >= 0.8


# --------------------------------------------------------------------------- #
# Вызов LLM с таймаутом и ретраями
# --------------------------------------------------------------------------- #
async def _call(client: LLMClient, settings: Settings, task: str, prompts: tuple[str, str],
                schema, context: dict[str, Any]):
    system, user = prompts
    last: Exception | None = None
    for attempt in range(1, settings.max_retries + 1):
        t0 = time.perf_counter()
        try:
            res = await asyncio.wait_for(
                client.generate(task=task, system=system, user=user, schema=schema, context=context),
                timeout=settings.timeout_s,
            )
            log.info("ai task=%s ok attempt=%d %.2fs", task, attempt, time.perf_counter() - t0)
            return res
        except Exception as e:  # noqa: BLE001 — сетевые/валидационные/квотные ошибки провайдеров
            last = e
            log.warning("ai task=%s failed attempt=%d/%d after %.2fs: %r",
                        task, attempt, settings.max_retries, time.perf_counter() - t0, e)
            if attempt < settings.max_retries:
                await asyncio.sleep(1.5 * attempt)
    raise AIEngineError(f"LLM task '{task}' failed after {settings.max_retries} attempts: {last!r}") from last


# --------------------------------------------------------------------------- #
# Главная функция
# --------------------------------------------------------------------------- #
async def generate_ai_insights(
    syllabus_text: str,
    top_skills: Iterable[Any],
    region_mode: str,
    *,
    target_role: Optional[str] = None,
    city: Optional[str] = None,
    free_resources: Optional[Iterable[Any]] = None,
    language: Optional[str] = None,
    client: Optional[LLMClient] = None,
) -> AIResponseSchema:
    """Фичи №1, №2, №4, №5, №6.

    syllabus_text  — чистый текст PDF (после pdf_parser Backend 2)
    top_skills     — топ навыков роли из БД (demand_percentage = % вакансий)
    region_mode    — "local" | "remote"
    free_resources — (опц.) таблица free_resources от data-инженера, уже отфильтрованная
    language       — (опц.) принудительный язык ответа; по умолчанию = язык силлабуса
    """
    settings = get_settings()
    if region_mode not in ("local", "remote"):
        raise ValueError(f"region_mode must be 'local' or 'remote', got {region_mode!r}")
    skills = coerce_skills(top_skills)
    if not skills:
        raise ValueError("top_skills is empty: нечего сравнивать с силлабусом")
    text = prepare_syllabus(syllabus_text, settings.max_syllabus_chars)
    if not text:
        raise ValueError("syllabus_text is empty")

    lang = language if language in ("ru", "kk", "en") else detect_language(text)
    role = (target_role or "the target role").strip()
    catalog = ResourceCatalog.from_external(free_resources) if free_resources else ResourceCatalog.builtin()
    client = client or get_client(settings)
    index = SkillIndex(skills)
    t_start = time.perf_counter()

    # ---------------- Стадия 1: анализ силлабуса || резюме ---------------- #
    ctx1 = {"syllabus": text, "skills": skills, "lang": lang, "role": role}
    analysis_res, resume_res = await asyncio.gather(
        _call(client, settings, "analysis", block_1(lang, role, skills, text), SyllabusAnalysisLLM, ctx1),
        _call(client, settings, "resume", block_6(lang, text), ResumeBulletsLLM, ctx1),
        return_exceptions=True,
    )
    if isinstance(analysis_res, BaseException):
        raise analysis_res if isinstance(analysis_res, AIEngineError) else AIEngineError(str(analysis_res))
    analysis: SyllabusAnalysisLLM = analysis_res

    # Подтверждаем covered_skills цитатами из силлабуса (защита от галлюцинаций)
    text_tokens = set(re.findall(r"\w+", text.lower()))
    covered: dict[str, SkillDemand] = {}
    for cs in analysis.covered_skills:
        sk = index.resolve(cs.skill)
        if sk and _evidence_ok(cs.evidence, text_tokens):
            covered[norm(sk.name)] = sk
        else:
            log.info("covered_skill dropped (no evidence): %r / %r", cs.skill, cs.evidence)
    covered_list = list(covered.values())
    blind = [s for s in skills if norm(s.name) not in covered]  # уже по убыванию спроса
    blind3 = blind[:3] if blind else skills[:3]
    matched = _dedupe(analysis.matched_topics)[:12]

    # ---------------- Стадия 2: роадмап+регион || пет-проект --------------- #
    ctx2 = {"lang": lang, "role": role, "blind": blind, "blind3": blind3, "known": matched,
            "region_mode": region_mode, "city": city, "catalog": catalog, "syllabus": text, "skills": skills}
    roadmap_coro = (
        _call(client, settings, "roadmap",
              block_2_5(lang, role, region_mode, city, covered_list, blind,
                        catalog.for_prompt([s.name for s in blind], lang)),
              RoadmapPlanLLM, ctx2)
        if blind else _noop()
    )
    plan_res, project_res = await asyncio.gather(
        roadmap_coro,
        _call(client, settings, "project", block_4(lang, role, matched, blind3), BridgeProject, ctx2),
        return_exceptions=True,
    )
    if isinstance(plan_res, BaseException):
        raise plan_res if isinstance(plan_res, AIEngineError) else AIEngineError(str(plan_res))

    # ---------------- ROI (детерминированно) ------------------------------- #
    raw_steps: list[RawStep] = []
    region_advice = t(lang, "region_full")
    if plan_res is not None:
        region_advice = plan_res.region_advice.strip() or region_advice
        raw_steps = [
            RawStep(title=s.title.strip(), description=s.description.strip(),
                    skills_covered=list(s.skills_covered), hours_to_learn=int(s.hours_to_learn or 0),
                    resource_ids=list(s.resource_ids))
            for s in plan_res.steps
        ]
    roi = compute_roi(
        skills, covered_list, raw_steps,
        cap=settings.roi_cap, base_min=settings.roi_base_min, base_max=settings.roi_base_max,
        fallback_title=t(lang, "step_title", skills="{skills}"),
        fallback_desc=t(lang, "step_desc", skills="{skills}"),
    )

    roadmap: list[RoadmapStep] = []
    for i, st in enumerate(roi.steps, 1):
        names = [s.name for s in st.skills]
        items = [catalog.get(rid) for rid in st.resource_ids]
        items = [x for x in items if x] or catalog.search(names, lang, limit=2)
        roadmap.append(RoadmapStep(
            id=f"step_{i}", title=st.title, description=st.description, skills_covered=names,
            hours_to_learn=st.hours_to_learn, roi_boost=st.roi_boost,
            resources=[Resource(title=x["title"], url=x["url"], language=x["language"], kind=x["kind"])
                       for x in _dedupe_by(items, "id")[:3]],
        ))

    # ---------------- Пет-проект и резюме: проверка и мягкая деградация ---- #
    bridge = _finalize_project(project_res, blind3, matched)
    bullets = _finalize_bullets(resume_res)

    log.info("ai total=%.2fs lang=%s covered=%d blind=%d steps=%d base=%d projected=%d",
             time.perf_counter() - t_start, lang, len(covered_list), len(blind), len(roadmap),
             roi.base_match_score, roi.projected_match_score)

    return AIResponseSchema(
        language=lang,
        summary=analysis.summary.strip(),
        matched_topics=matched,
        outdated_topics=_dedupe(analysis.outdated_topics)[:5],
        blind_spots=[s.name for s in blind[:MAX_BLIND_SPOTS_IN_RESPONSE]],
        base_match_score=roi.base_match_score,
        projected_match_score=roi.projected_match_score,
        total_hours=roi.total_hours,
        roadmap=roadmap,
        bridge_project=bridge,
        region_mode=region_mode,
        region_advice=region_advice,
        resume_bullets=bullets,
    )


# --------------------------------------------------------------------------- #
# Помощники
# --------------------------------------------------------------------------- #
async def _noop():
    return None


def _dedupe(items: Iterable[str]) -> list[str]:
    seen, out = set(), []
    for x in items or []:
        x = (x or "").strip()
        k = x.lower()
        if x and k not in seen:
            seen.add(k)
            out.append(x)
    return out


def _dedupe_by(items: list[dict], key: str) -> list[dict]:
    seen, out = set(), []
    for it in items:
        if it[key] not in seen:
            seen.add(it[key])
            out.append(it)
    return out


def _finalize_project(res, blind3: list[SkillDemand], matched: list[str]) -> Optional[BridgeProject]:
    """Деградация: сбой/мусор -> None. Гарантируем, что стек содержит 3 слепые зоны из БД."""
    if res is None or isinstance(res, BaseException):
        log.error("bridge project unavailable: %r", res)
        return None
    tasks = [x.strip() for x in res.tasks if x and x.strip()]
    if not res.title.strip() or len(tasks) < 3:
        log.error("bridge project rejected: empty title or <3 tasks")
        return None
    stack = _dedupe(res.tech_stack)
    have = {norm(x) for x in stack}
    for s in blind3:
        if norm(s.name) not in have:
            stack.append(s.name)
    return BridgeProject(
        title=res.title.strip(),
        description=res.description.strip(),
        architecture_idea=res.architecture_idea.strip(),
        tech_stack=stack,
        tasks=tasks[:8],
        uses_syllabus_topics=_dedupe(res.uses_syllabus_topics)[:5] or matched[:3],
        uses_blind_spots=[s.name for s in blind3],
    )


def _finalize_bullets(res) -> list[ResumeBullet]:
    if res is None or isinstance(res, BaseException):
        log.error("resume bullets unavailable: %r", res)
        return []
    out, seen = [], set()
    for b in res.bullets:
        text = b.hr_resume_bullet.strip()
        if not text or text.lower() in seen:
            continue
        seen.add(text.lower())
        out.append(ResumeBullet(original_topic=b.original_topic.strip(), hr_resume_bullet=text,
                                tools=_dedupe(b.tools), metric_hint=b.metric_hint.strip()))
        if len(out) == MAX_RESUME_BULLETS:
            break
    return out
