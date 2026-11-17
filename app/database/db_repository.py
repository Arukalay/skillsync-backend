"""Asynchronous database repository for Market Pulse (Feature 3) with JSON fallback."""

import json
import logging
from pathlib import Path
from typing import Any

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


def _normalize_role(target_role: str) -> str:
    """Нормализует пользовательский ввод роли к ключу справочника."""
    cleaned = target_role.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "backend": "backend",
        "backend_developer": "backend",
        "python": "backend",
        "frontend": "frontend",
        "frontend_developer": "frontend",
        "react": "frontend",
        "data_analyst": "data_analyst",
        "data": "data_analyst",
        "analyst": "data_analyst",
    }
    return aliases.get(cleaned, "backend")


def _normalize_region(region_mode: str) -> str:
    """Нормализует режим региона к 'local' или 'remote'."""
    cleaned = region_mode.strip().lower()
    return "remote" if cleaned == "remote" else "local"


def _load_fallback_market_pulse(target_role: str, region_mode: str) -> MarketPulse:
    """Загружает актуальный срез рынка из локального fallback_market.json."""
    role_key = _normalize_role(target_role)
    region_key = _normalize_region(region_mode)

    with open(FALLBACK_JSON_PATH, "r", encoding="utf-8") as f:
        raw_data: dict[str, Any] = json.load(f)

    role_block = raw_data.get(role_key) or raw_data["backend"]
    market_slice = role_block.get(region_key) or role_block["local"]

    return MarketPulse(
        target_role=role_key,
        region_mode=region_key,  # type: ignore[arg-type]
        total_vacancies=market_slice["total_vacancies"],
        average_salary_kzt=market_slice["average_salary_kzt"],
        top_skills=[SkillDemand(**item) for item in market_slice["top_skills"]],
        live_vacancies=[LiveVacancy(**item) for item in market_slice["live_vacancies"]],
        data_source="fallback_snapshot",
    )


async def fetch_market_pulse(target_role: str, region_mode: str) -> MarketPulse:
    """Получает статистику рынка труда по роли и региону из SQL-БД с откатом на JSON.

    Args:
        target_role: Целевая роль ('backend', 'frontend', 'data_analyst').
        region_mode: Режим региона ('local' для РК или 'remote' для удалёнки).

    Returns:
        MarketPulse: Валидированная структура для Фичи 3 («Пульс рынка»).
    """
    role_key = _normalize_role(target_role)
    region_key = _normalize_region(region_mode)

    try:
        async with async_session_factory() as session:
            # =========================================================================
            # TODO [DATA ENGINEER / SQL LAYER]:
            # Подключите реальные SQL-запросы к таблицам `vacancies` и `vacancy_skills`.
            # Пример ожидаемой логики:
            #
            # 1. Подсчёт количества вакансий и средней зарплаты в KZT:
            #    stmt_stats = text("""
            #        SELECT
            #            COUNT(id) AS total_vacancies,
            #            COALESCE(ROUND(AVG(salary_kzt)), 0) AS average_salary_kzt
            #        FROM vacancies
            #        WHERE role = :role AND region_mode = :region_mode
            #    """)
            #    stats_row = (await session.execute(stmt_stats, {"role": role_key, "region_mode": region_key})).one()
            #    if stats_row.total_vacancies == 0:
            #        raise ValueError("No vacancies found in SQL database for given filters")
            #
            # 2. Топ-6 навыков с процентом встречаемости:
            #    stmt_skills = text("""
            #        SELECT skill_name, demand_percentage
            #        FROM vacancy_skills_agg
            #        WHERE role = :role AND region_mode = :region_mode
            #        ORDER BY demand_percentage DESC
            #        LIMIT 6
            #    """)
            #
            # 3. Топ-3 живые вакансии со ссылками на hh.kz:
            #    stmt_vacancies = text("""
            #        SELECT title, company, city, salary_range_kzt, url
            #        FROM vacancies
            #        WHERE role = :role AND region_mode = :region_mode
            #        ORDER BY published_at DESC
            #        LIMIT 3
            #    """)
            # =========================================================================
            _ = session
            raise NotImplementedError(
                "SQL-таблицы вакансий ещё не подключены — выполняется штатный откат на fallback_market.json."
            )

    except Exception as exc:
        logger.warning(
            "SQL-запрос для MarketPulse (role=%s, region=%s) недоступен (%s). "
            "Используется резервный снимок fallback_market.json.",
            role_key,
            region_key,
            exc,
        )
        return _load_fallback_market_pulse(target_role=role_key, region_mode=region_key)
