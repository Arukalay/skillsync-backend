"""Клиенты LLM со Structured Outputs.

  * GeminiClient — google-genai, response_schema=<Pydantic-класс> (гарантированный JSON по схеме)
  * OpenAIClient — chat.completions.parse(response_format=<Pydantic-класс>)
  * MockClient   — офлайн-эвристика без сети; для разработки, тестов и CI.
                   НЕ заменяет LLM по качеству, но выдаёт ответы нужной формы.

Все клиенты реализуют один метод:
    await client.generate(task=..., system=..., user=..., schema=<класс>, context={...})
`context` нужен только MockClient; реальные клиенты его игнорируют.
"""
from __future__ import annotations

import re
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

from .config import Settings, get_settings
from .i18n import t
from .schemas import (
    BridgeProject,
    CoveredSkillLLM,
    ResumeBullet,
    ResumeBulletsLLM,
    RoadmapPlanLLM,
    RoadmapStepLLM,
    SyllabusAnalysisLLM,
)

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


class LLMClient(Protocol):
    async def generate(self, *, task: str, system: str, user: str,
                       schema: type[T], context: dict[str, Any]) -> T: ...


# --------------------------------------------------------------------------- #
# Gemini
# --------------------------------------------------------------------------- #
class GeminiClient:
    def __init__(self, settings: Settings):
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY не задан")
        from google import genai  # ленивый импорт: пакет нужен только для этого провайдера
        from google.genai import types

        self._types = types
        self._client = genai.Client(api_key=settings.gemini_api_key)
        self._model = settings.gemini_model
        self._temperature = settings.temperature

    async def generate(self, *, task, system, user, schema, context):
        cfg = self._types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
            temperature=self._temperature,
        )
        resp = await self._client.aio.models.generate_content(
            model=self._model, contents=user, config=cfg
        )
        parsed = getattr(resp, "parsed", None)
        if isinstance(parsed, schema):
            return parsed
        if not getattr(resp, "text", None):
            raise LLMError(f"Gemini вернул пустой ответ для задачи {task}")
        return schema.model_validate_json(resp.text)


# --------------------------------------------------------------------------- #
# OpenAI
# --------------------------------------------------------------------------- #
class OpenAIClient:
    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise LLMError("OPENAI_API_KEY не задан")
        from openai import AsyncOpenAI

        self._client = AsyncOpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model
        self._temperature = settings.temperature

    async def generate(self, *, task, system, user, schema, context):
        kwargs: dict[str, Any] = {}
        # reasoning-модели (gpt-5*, o*) не принимают temperature
        if not re.match(r"^(gpt-5|o\d)", self._model):
            kwargs["temperature"] = self._temperature
        resp = await self._client.beta.chat.completions.parse(
            model=self._model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format=schema,
            **kwargs,
        )
        msg = resp.choices[0].message
        if getattr(msg, "refusal", None):
            raise LLMError(f"OpenAI отказался отвечать: {msg.refusal}")
        if msg.parsed is None:
            raise LLMError(f"OpenAI вернул пустой ответ для задачи {task}")
        return msg.parsed


# --------------------------------------------------------------------------- #
# Mock (эвристика, без сети)
# --------------------------------------------------------------------------- #
_LEGACY = ("pascal", "delphi", "flash", "visual basic", "foxpro", "turbo c", "fortran", "cobol",
           "actionscript", "silverlight", "паскаль", "делфи", "фортран", "кобол")
_ACADEMIC = re.compile(
    r"(лаборатор|курсов|практическ|зертхана|курстық|практикалық|laborator|\blab\b|coursework|term project|practical|assignment|project)",
    re.IGNORECASE,
)


def _has_word(text: str, word: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(word.lower()) + r"(?!\w)", text.lower()) is not None


def _lines(text: str) -> list[str]:
    out = []
    for ln in text.splitlines():
        ln = ln.strip(" \t-•*")
        if 8 <= len(ln) <= 140:
            out.append(ln)
    return out


class MockClient:
    async def generate(self, *, task, system, user, schema, context):
        return getattr(self, f"_{task}")(context)

    def _analysis(self, c):
        text, skills, lang = c["syllabus"], c["skills"], c["lang"]
        lines = _lines(text)
        covered, matched = [], []
        for s in skills:
            ev = next((ln for ln in lines if _has_word(ln, s.name)), None)
            if ev:
                words = ev.split()
                covered.append(CoveredSkillLLM(skill=s.name, evidence=" ".join(words[:15])))
                if ev not in matched:
                    matched.append(ev)
        outdated = [ln for ln in lines if any(k in ln.lower() for k in _LEGACY)][:5]
        return SyllabusAnalysisLLM(
            summary=t(lang, "summary", n=len(covered), m=len(skills) - len(covered), role=c["role"]),
            syllabus_topics=lines[:20],
            matched_topics=matched[:10],
            outdated_topics=outdated,
            covered_skills=covered,
        )

    def _roadmap(self, c):
        blind, lang, catalog = c["blind"], c["lang"], c["catalog"]
        steps = []
        for i in range(0, min(len(blind), 10), 2):
            chunk = blind[i:i + 2]
            names = ", ".join(s.name for s in chunk)
            res = catalog.search([s.name for s in chunk], lang, limit=2)
            steps.append(RoadmapStepLLM(
                title=t(lang, "step_title", skills=names),
                description=t(lang, "step_desc", skills=names),
                skills_covered=[s.name for s in chunk],
                hours_to_learn=10 * len(chunk),
                resource_ids=[r["id"] for r in res],
            ))
        key = "region_local" if c["region_mode"] == "local" else "region_remote"
        return RoadmapPlanLLM(steps=steps, region_advice=t(lang, key, city=c.get("city") or "—"))

    def _project(self, c):
        lang, blind3, known = c["lang"], c["blind3"], c["known"]
        names = [s.name for s in blind3]
        pad = (names + names + names)[:3] if names else ["Git", "Git", "Git"]
        joined = ", ".join(names)
        return BridgeProject(
            title=t(lang, "project_title", skills=joined),
            description=t(lang, "project_desc", skills=joined),
            architecture_idea=t(lang, "project_arch", skills=joined),
            tech_stack=names,
            tasks=t(lang, "project_tasks", s1=pad[0], s2=pad[1], s3=pad[2]),
            uses_syllabus_topics=known[:3],
            uses_blind_spots=names,
        )

    def _resume(self, c):
        lang, text, skills = c["lang"], c["syllabus"], c["skills"]
        bullets = []
        for ln in _lines(text):
            if not _ACADEMIC.search(ln):
                continue
            tools = [s.name for s in skills if _has_word(ln, s.name)][:3] or ["—"]
            bullets.append(ResumeBullet(
                original_topic=ln,
                hr_resume_bullet=t(lang, "resume_bullet", topic=ln[:80], tools=", ".join(tools)),
                tools=tools,
                metric_hint=t(lang, "metric_hint"),
            ))
            if len(bullets) == 5:
                break
        return ResumeBulletsLLM(bullets=bullets)


def get_client(settings: Settings | None = None) -> LLMClient:
    s = settings or get_settings()
    if s.provider == "gemini":
        return GeminiClient(s)
    if s.provider == "openai":
        return OpenAIClient(s)
    if s.provider == "mock":
        return MockClient()
    raise LLMError(f"Неизвестный LLM_PROVIDER: {s.provider!r} (gemini | openai | mock)")
