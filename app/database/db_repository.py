"""Asynchronous database repository for Market Pulse (Feature 3) with JSON fallback.

Роли НЕ зашиты в код. Список ролей берётся из SQL (DISTINCT role) и дополняется ключами
fallback_market.json. Неизвестная роль больше не превращается молча в 'backend':
вместо этого поднимается RoleNotFoundError (подкласс ValueError -> HTTP 422 в main.py).

Ожидаемая схема SQL (по TODO из исходного файла; data-инженер подтверждает имена колонок):
  vacancies(id, role, region_mode, salary_kzt, title, company, city, salary_range_kzt, url, published_at)
  vacancy_skills_agg(role, region_mode, skill_name, demand_percentage)   # demand_percentage: 0..100
"""
from __future__ import annotations

import difflib
import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings
from app.schemas import LiveVacancy, MarketPulse, SkillDemand

logger = logging.getLogger("skillsync.db")

FALLBACK_JSON_PATH = Path(__file__).resolve().parent.parent / "data" / "fallback_market.json"

# Асинхронный движок SQLAlchemy для подключения к PostgreSQL или SQLite
engine = create_async_engine(settings.database_url, echo=False, future=True)
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

PULSE_TOP_SKILLS = 6       # сколько навыков показываем в «Пульсе рынка»
AI_TOP_SKILLS = 20         # сколько навыков отдаём ИИ для сравнения с силлабусом


class RoleNotFoundError(ValueError):
    """Роли нет ни в SQL-БД, ни в fallback-снимке."""


# Синонимы применяются только если целевая роль реально существует в данных.
_ALIASES = {
    "backend_developer": "backend",
    "python": "backend",
    "frontend_developer": "frontend",
    "react": "frontend",
    "data": "data_analyst",
    "analyst": "data_analyst",
}


def _slug(value: str) -> str:
    return value.strip().lower().replace("-", "_").replace(" ", "_")


def _normalize_region(region_mode: str) -> str:
    """Нормализует режим региона к 'local' или 'remote'."""
    return "remote" if region_mode.strip().lower() == "remote" else "local"


@lru_cache(maxsize=1)
def _read_fallback() -> dict[str, Any]:
    with open(FALLBACK_JSON_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


async def list_roles() -> list[str]:
    """Все доступные роли: SQL (DISTINCT role) + fallback_market.json."""
    roles = set(_read_fallback().keys())
    try:
        async with async_session_factory() as session:
            rows = await session.execute(text("SELECT DISTINCT role FROM vacancy_skills_agg"))
            roles |= {r[0] for r in rows.all() if r[0]}
    except Exception as exc:  # БД не подключена / таблицы нет — работаем по fallback
        logger.info("Список ролей из SQL недоступен (%s), используется fallback", exc)
    return sorted(roles)


async def resolve_role(target_role: str) -> str:
    """Приводит ввод пользователя к существующей роли: точное совпадение -> синоним -> похожее написание."""
    roles = await list_roles()
    slug = _slug(target_role)
    if slug in roles:
        return slug
    alias = _ALIASES.get(slug)
    if alias in roles:
        return alias
    close = difflib.get_close_matches(slug, roles, n=1, cutoff=0.75)
    if close:
        return close[0]
    raise RoleNotFoundError(f"Роль '{target_role}' не найдена. Доступные роли: {', '.join(roles)}")


def _load_fallback_market_pulse(role_key: str, region_key: str) -> MarketPulse:
    """Срез рынка из fallback_market.json (если такой роли там нет — честная ошибка, а не чужие данные)."""
    role_block = _read_fallback().get(role_key)
    if role_block is None:
        raise RoleNotFoundError(f"Для роли '{role_key}' нет данных ни в SQL, ни в fallback_market.json")
    market_slice = role_block.get(region_key) or next(iter(role_block.values()))
    return MarketPulse(
        target_role=role_key,
        region_mode=region_key,  # type: ignore[arg-type]
        total_vacancies=market_slice["total_vacancies"],
        average_salary_kzt=market_slice["average_salary_kzt"],
        top_skills=[SkillDemand(**item) for item in market_slice["top_skills"]],
        live_vacancies=[LiveVacancy(**item) for item in market_slice["live_vacancies"]],
        data_source="fallback_snapshot",
    )


async def _sql_top_skills(session: AsyncSession, role: str, region: str, limit: int) -> list[SkillDemand]:
    rows = (
        await session.execute(
            text(
                """
                SELECT skill_name, demand_percentage
                FROM vacancy_skills_agg
                WHERE role = :role AND region_mode = :region_mode
                ORDER BY demand_percentage DESC
                LIMIT :limit
                """
            ),
            {"role": role, "region_mode": region, "limit": limit},
        )
    ).mappings().all()
    return [
        SkillDemand(skill=str(r["skill_name"]), demand_percentage=min(100.0, max(0.0, float(r["demand_percentage"]))))
        for r in rows
    ]


async def fetch_market_pulse(target_role: str, region_mode: str) -> MarketPulse:
    """Фича 3: статистика рынка по роли и региону из SQL с откатом на JSON."""
    role_key = await resolve_role(target_role)  # RoleNotFoundError не глотаем
    region_key = _normalize_region(region_mode)
    params = {"role": role_key, "region_mode": region_key}

    try:
        async with async_session_factory() as session:
            stats = (
                await session.execute(
                    text(
                        """
                        SELECT COUNT(id) AS total_vacancies,
                               COALESCE(ROUND(AVG(salary_kzt)), 0) AS average_salary_kzt
                        FROM vacancies
                        WHERE role = :role AND region_mode = :region_mode
                        """
                    ),
                    params,
                )
            ).mappings().one()
            if not stats["total_vacancies"]:
                raise ValueError("No vacancies found in SQL database for given filters")

            skills = await _sql_top_skills(session, role_key, region_key, PULSE_TOP_SKILLS)
            if not skills:
                raise ValueError("No skills found in SQL database for given filters")

            vac_rows = (
                await session.execute(
                    text(
                        """
                        SELECT title, company, city, salary_range_kzt, url
                        FROM vacancies
                        WHERE role = :role AND region_mode = :region_mode
                        ORDER BY published_at DESC
                        LIMIT 3
                        """
                    ),
                    params,
                )
            ).mappings().all()

        return MarketPulse(
            target_role=role_key,
            region_mode=region_key,  # type: ignore[arg-type]
            total_vacancies=int(stats["total_vacancies"]),
            average_salary_kzt=int(stats["average_salary_kzt"] or 0),
            top_skills=skills,
            live_vacancies=[
                LiveVacancy(
                    title=str(r["title"] or ""),
                    company=str(r["company"] or ""),
                    city=str(r["city"] or ""),
                    salary_range_kzt=str(r["salary_range_kzt"] or ""),
                    url=str(r["url"] or ""),
                )
                for r in vac_rows
            ],
            data_source="sql_database",
        )
    except Exception as exc:
        logger.warning(
            "SQL для MarketPulse (role=%s, region=%s) недоступен (%s). Используется fallback_market.json.",
            role_key, region_key, exc,
        )
        return _load_fallback_market_pulse(role_key, region_key)


async def fetch_ai_skills(target_role: str, region_mode: str, limit: int = AI_TOP_SKILLS) -> list[SkillDemand]:
    """Топ-N навыков роли для сравнения с силлабусом (ИИ нужно больше, чем показывается в «Пульсе»)."""
    role_key = await resolve_role(target_role)
    region_key = _normalize_region(region_mode)
    try:
        async with async_session_factory() as session:
            skills = await _sql_top_skills(session, role_key, region_key, limit)
        if skills:
            return skills
    except Exception as exc:
        logger.warning("SQL-навыки для ИИ недоступны (%s), берём из fallback", exc)
    return _load_fallback_market_pulse(role_key, region_key).top_skills