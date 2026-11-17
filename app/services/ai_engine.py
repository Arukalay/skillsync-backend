"""AI analysis engine slot for Backend 1 + realistic Kazakhstani mock payload."""

import asyncio
from typing import Literal

from app.config import settings
from app.schemas import (
    AnalyzeResponse,
    BridgeProject,
    FreeResource,
    MarketPulse,
    ResumeBullet,
    RoadmapStep,
    SyllabusXRay,
)


async def generate_ai_analysis(
    syllabus_text: str,
    market_pulse: MarketPulse,
    target_role: str,
    region_mode: Literal["local", "remote"],
) -> AnalyzeResponse:
    """Генерирует комплексный ИИ-анализ силлабуса по 6 продуктовым фичам SkillSync AI.

    =============================================================================
    ИНТЕГРАЦИОННЫЙ СЛОТ ДЛЯ РАЗРАБОТЧИКА BACKEND 1 (LLM / PROMPT ENGINEERING):
    -----------------------------------------------------------------------------
    Входные аргументы, которые гарантированно передаёт инфраструктурный слой:
      1. `syllabus_text` (str): Очищенный текст PDF-силлабуса студента (100..15000 симв.).
      2. `market_pulse` (MarketPulse): Реальные данные рынка труда из SQL-БД / JSON
         (кол-во вакансий, средняя зарплата в KZT, топ-6 навыков с %, живые вакансии hh.kz).
      3. `target_role` (str): Целевая IT-роль ('backend', 'frontend', 'data_analyst').
      4. `region_mode` (Literal['local', 'remote']):
         - 'local': акцент на требования IT-компаний Казахстана (Kaspi, Kolesa, Freedom, Halyk),
           включение локальных бесплатных курсов (Skills.enbek.kz, Astana Hub).
         - 'remote': акцент на международную/СНГ удалёнку, англоязычную документацию и CI/CD.

    Что необходимо реализовать в этом методе при подключении LLM (Gemini / OpenAI / Claude):
      - Использовать `settings.ai_api_key` из `app.config`.
      - Передать в LLM `syllabus_text`, `market_pulse.model_dump_json()` и `region_mode`.
      - Использовать Structured Outputs (`response_schema=AnalyzeResponse`), чтобы ответ LLM
        на 100% соответствовал Pydantic-схеме `AnalyzeResponse`.
      - Обязательно вложить переданный объект `market_pulse` в поле `AnalyzeResponse.market_pulse`,
        чтобы цифры зарплат, вакансий и ссылки на hh.kz оставались фактологически точными из БД.
    =============================================================================
    """
    _ = settings.ai_api_key
    _ = syllabus_text

    # Имитация короткой сетевой задержки LLM-инференса для реалистичного UX на демо
    await asyncio.sleep(0.15)

    normalized_role = market_pulse.target_role
    is_remote = region_mode == "remote"

    if normalized_role == "frontend":
        return _build_frontend_mock(market_pulse=market_pulse, is_remote=is_remote)
    if normalized_role == "data_analyst":
        return _build_data_analyst_mock(market_pulse=market_pulse, is_remote=is_remote)
    return _build_backend_mock(market_pulse=market_pulse, is_remote=is_remote)


def _build_backend_mock(market_pulse: MarketPulse, is_remote: bool) -> AnalyzeResponse:
    """Реалистичный мок-ответ для роли Backend Developer (Казахстан / Remote)."""
    region_label = "удалённого рынка (СНГ / Global)" if is_remote else "IT-рынка Казахстана (Алматы / Астана)"

    roadmap = [
        RoadmapStep(
            step_number=1,
            skill_name="FastAPI и асинхронный Python (asyncio, Pydantic v2)",
            why_needed=(
                f"Требуется в {market_pulse.top_skills[0].demand_percentage}% вакансий для {region_label}. "
                "Университетский курс даёт базовый синтаксис Python, но не покрывает продакшн-разработку REST API."
            ),
            hours_required=24,
            roi_boost=16.5,
            free_resources=[
                FreeResource(
                    title="Основы веб-разработки и Python для backend-инженеров",
                    platform="Skills.enbek.kz",
                    url="https://skills.enbek.kz/ru/catalog",
                    language="Русский / Қазақша",
                ),
                FreeResource(
                    title="Официальный туториал FastAPI (Async SQL & Pydantic)",
                    platform="FastAPI Official Docs",
                    url="https://fastapi.tiangolo.com/ru/tutorial/",
                    language="Русский / English",
                ),
            ],
        ),
        RoadmapStep(
            step_number=2,
            skill_name="Проектирование БД в PostgreSQL, индексы и SQLAlchemy 2.0",
            why_needed=(
                f"SQL и оптимизация запросов встречаются в {market_pulse.top_skills[1].demand_percentage}% вакансий "
                "компаний уровня Kaspi.kz, Kolesa Group и Freedom Bank."
            ),
            hours_required=20,
            roi_boost=14.0,
            free_resources=[
                FreeResource(
                    title="Интерактивный тренажёр по SQL и проектированию реляционных БД",
                    platform="Stepik (Бесплатный курс)",
                    url="https://stepik.org/catalog/search?free=true&q=SQL%20PostgreSQL",
                    language="Русский",
                ),
                FreeResource(
                    title="Базы данных и работа с SQL для начинающих специалистов",
                    platform="Skills.enbek.kz",
                    url="https://skills.enbek.kz/ru/catalog",
                    language="Русский / Қазақша",
                ),
            ],
        ),
        RoadmapStep(
            step_number=3,
            skill_name="Контейнеризация (Docker, Docker Compose) и Git CI/CD",
            why_needed=(
                f"Навыки деплоя и работы в Linux-окружении указаны в {market_pulse.top_skills[2].demand_percentage}% вакансий. "
                "Позволяют упаковать пет-проект для рекрутера в один клик."
            ),
            hours_required=14,
            roi_boost=11.5,
            free_resources=[
                FreeResource(
                    title="Docker и основы DevOps для разработчиков",
                    platform="Stepik (Бесплатный курс)",
                    url="https://stepik.org/catalog/search?free=true&q=Docker",
                    language="Русский",
                ),
            ],
        ),
    ]

    return AnalyzeResponse(
        target_role=market_pulse.target_role,
        region_mode=market_pulse.region_mode,
        base_match_score=46.0,
        potential_match_score=88.0,
        total_roadmap_hours=sum(step.hours_required for step in roadmap),
        syllabus_xray=SyllabusXRay(
            matched_topics=[
                "Алгоритмы и структуры данных (сложность O(n), хэш-таблицы, деревья)",
                "Объектно-ориентированное программирование (ООП, SOLID-принципы)",
                "Базовые реляционные модели данных и нормализация (1НФ–3НФ)",
                "Сетевые протоколы (HTTP/HTTPS, TCP/IP, модель OSI)",
            ],
            outdated_topics=[
                "Синхронный CGI / устаревшие монолитные шаблонизаторы без API-слоя",
                "Ручное управление локальными файлами вместо транзакционных СУБД",
                "Теоретическое проектирование схем без использования миграций (Alembic)",
            ],
            blind_spots=[
                "Асинхронное программирование (asyncio, неблокирующий I/O)",
                "Современные веб-фреймворки (FastAPI / Django REST Framework)",
                "Контейнеризация приложений (Docker, docker-compose)",
                "Кэширование и брокеры сообщений (Redis / RabbitMQ)",
                "Автоматизированное тестирование API (Pytest, httpx)",
            ],
        ),
        roi_roadmap=roadmap,
        market_pulse=market_pulse,
        bridge_project=BridgeProject(
            project_title="KazFinPulse — Асинхронный агрегатор и трекер транзакций с аналитикой кэшбэка",
            concept_summary=(
                "Микросервисный REST API на базе алгоритмов обработки графов и реляционной алгебры из силлабуса, "
                "обогащённый стеком финтех-компаний Казахстана (FastAPI + PostgreSQL + Redis + Docker)."
            ),
            bridged_academic_skills=[
                "Нормализация реляционных схем БД (3НФ)",
                "Алгоритмы категоризации и агрегации потоковых данных",
                "Принципы ООП и архитектурные паттерны (Repository / Service Layer)",
            ],
            new_market_skills=[
                "FastAPI + Pydantic v2",
                "PostgreSQL + SQLAlchemy Async + Alembic",
                "Redis (кэширование аналитических отчётов)",
                "Docker Compose + Pytest",
            ],
            tech_stack=["Python 3.11", "FastAPI", "PostgreSQL", "Redis", "Docker", "Pytest"],
            technical_specification=[
                "Реализовать JWT-аутентификацию пользователей и ролевую модель доступа (RBAC).",
                "Спроектировать нормализованную схему PostgreSQL (users, accounts, transactions, categories) с индексами под частые выборки.",
                "Реализовать эндпоинт аналитики расходов за период с кэшированием результатов в Redis (TTL 5 минут).",
                "Написать интеграционные тесты на Pytest с покрытием критических сценариев > 80%.",
                "Упаковать сервис, БД и Redis в единый docker-compose.yml с автоматическим запуском миграций.",
            ],
            estimated_hours=32,
        ),
        resume_bullets=[
            ResumeBullet(
                academic_activity="Лабораторная работа: Проектирование реляционной базы данных и SQL-запросов",
                xyz_bullet=(
                    "Спроектировал нормализованную реляционную базу данных (3НФ) на 12 сущностей в PostgreSQL, "
                    "ускорив выполнение сложных аналитических SELECT-запросов на 45% за счёт композитных B-tree индексов."
                ),
                highlighted_keywords=["PostgreSQL", "SQL", "Нормализация БД", "Индексирование", "Оптимизация запросов"],
            ),
            ResumeBullet(
                academic_activity="Курсовая работа: Реализация алгоритмов поиска и обработки структур данных",
                xyz_bullet=(
                    "Разработал модуль высокоскоростной фильтрации и индексации записей на Python с использованием хэш-таблиц, "
                    "снизив временную сложность поиска с O(n) до O(1) на наборе из 100 000+ объектов."
                ),
                highlighted_keywords=["Python", "Алгоритмы и структуры данных", "Оптимизация производительности", "ООП"],
            ),
            ResumeBullet(
                academic_activity="Практикум по компьютерным сетям и клиент-серверному взаимодействию",
                xyz_bullet=(
                    "Реализовал отказоустойчивый клиент-серверный REST API сервис с валидацией входных схем и обработкой ошибок, "
                    "обеспечив стабильную обработку 200+ параллельных HTTP-запросов без деградации времени отклика."
                ),
                highlighted_keywords=["REST API", "HTTP/HTTPS", "Client-Server Architecture", "Asyncio"],
            ),
        ],
    )


def _build_frontend_mock(market_pulse: MarketPulse, is_remote: bool) -> AnalyzeResponse:
    """Реалистичный мок-ответ для роли Frontend Developer."""
    roadmap = [
        RoadmapStep(
            step_number=1,
            skill_name="TypeScript и современный React (Hooks, компонентная архитектура)",
            why_needed=(
                f"React и TypeScript требуются в {market_pulse.top_skills[0].demand_percentage}% вакансий. "
                "Университетский курс ограничивается базовым HTML/CSS и ванильным JS."
            ),
            hours_required=26,
            roi_boost=18.0,
            free_resources=[
                FreeResource(
                    title="Frontend-разработка: современный JavaScript, HTML5 и CSS3",
                    platform="Skills.enbek.kz",
                    url="https://skills.enbek.kz/ru/catalog",
                    language="Русский / Қазақша",
                ),
                FreeResource(
                    title="Официальная документация React (Learn React)",
                    platform="React.dev",
                    url="https://ru.react.dev/learn",
                    language="Русский",
                ),
            ],
        ),
        RoadmapStep(
            step_number=2,
            skill_name="Управление состоянием (Zustand / Redux Toolkit) и работа с REST API",
            why_needed="Необходимо для создания сложных SPA-интерфейсов уровня маркетплейсов Kolesa.kz и Kaspi.",
            hours_required=16,
            roi_boost=13.5,
            free_resources=[
                FreeResource(
                    title="Веб-разработка и проектирование клиентских интерфейсов",
                    platform="Stepik (Бесплатный курс)",
                    url="https://stepik.org/catalog/search?free=true&q=React%20JavaScript",
                    language="Русский",
                ),
            ],
        ),
    ]

    return AnalyzeResponse(
        target_role=market_pulse.target_role,
        region_mode=market_pulse.region_mode,
        base_match_score=44.0,
        potential_match_score=75.5,
        total_roadmap_hours=sum(step.hours_required for step in roadmap),
        syllabus_xray=SyllabusXRay(
            matched_topics=[
                "Семантическая вёрстка HTML5 и каскадные таблицы стилей CSS3",
                "Основы программирования на JavaScript (DOM-дерево, события)",
                "Понимание протокола HTTP и формата обмена данными JSON",
            ],
            outdated_topics=[
                "Использование jQuery для манипуляции DOM",
                "Табличная и фиксированная вёрстка без адаптивности (Flexbox/Grid)",
            ],
            blind_spots=[
                "TypeScript (строгая типизация компонентов и API-контрактов)",
                "React 18+ / Next.js (SSR/SSG)",
                "State Management и кэширование запросов (TanStack Query)",
                "Сборщики проектов (Vite) и Tailwind CSS",
            ],
        ),
        roi_roadmap=roadmap,
        market_pulse=market_pulse,
        bridge_project=BridgeProject(
            project_title="KolesaLite — Витрина автообъявлений с умной фильтрацией и избранным",
            concept_summary="SPA-приложение на базе знаний DOM и HTTP из силлабуса, переведённое на стек React + TypeScript + Tailwind CSS.",
            bridged_academic_skills=["HTML5/CSS3 вёрстка", "Асинхронные HTTP-запросы (Fetch API)", "Алгоритмы фильтрации и сортировки массивов"],
            new_market_skills=["React 18", "TypeScript", "TanStack Query", "Tailwind CSS"],
            tech_stack=["React", "TypeScript", "Vite", "Tailwind CSS", "Zustand"],
            technical_specification=[
                "Реализовать каталог карточек с мгновенной фильтрацией по цене, городу и году выпуска.",
                "Добавить типизацию всех ответов API через TypeScript интерфейсы.",
                "Обеспечить полную мобильную адаптивность (Mobile-First) и сохранение избранного в localStorage.",
            ],
            estimated_hours=28,
        ),
        resume_bullets=[
            ResumeBullet(
                academic_activity="Лабораторная работа по веб-технологиям: создание интерактивного портала",
                xyz_bullet=(
                    "Разработал адаптивный веб-интерфейс на HTML5, CSS3 (Grid/Flexbox) и JavaScript, "
                    "повысив оценку удобства отображения на мобильных устройствах до 98/100 по Google Lighthouse."
                ),
                highlighted_keywords=["HTML5", "CSS3", "JavaScript", "Responsive Design", "Lighthouse"],
            ),
        ],
    )


def _build_data_analyst_mock(market_pulse: MarketPulse, is_remote: bool) -> AnalyzeResponse:
    """Реалистичный мок-ответ для роли Data Analyst."""
    roadmap = [
        RoadmapStep(
            step_number=1,
            skill_name="Продвинутый SQL (оконные функции, CTE, ClickHouse)",
            why_needed=f"SQL — главный инструмент аналитика, указан в {market_pulse.top_skills[0].demand_percentage}% вакансий.",
            hours_required=18,
            roi_boost=19.0,
            free_resources=[
                FreeResource(
                    title="Анализ данных и SQL для начинающих аналитиков",
                    platform="Skills.enbek.kz",
                    url="https://skills.enbek.kz/ru/catalog",
                    language="Русский / Қазақша",
                ),
            ],
        ),
        RoadmapStep(
            step_number=2,
            skill_name="Python для анализа данных (Pandas, NumPy) и BI-дашборды",
            why_needed="Автоматизация продуктовых отчётов и когортного анализа в Kaspi, Kolesa и Halyk.",
            hours_required=22,
            roi_boost=15.5,
            free_resources=[
                FreeResource(
                    title="Введение в Data Science и машинное обучение (Pandas)",
                    platform="Stepik (Бесплатный курс)",
                    url="https://stepik.org/catalog/search?free=true&q=Pandas%20%D0%B0%D0%BD%D0%B0%D0%BB%D0%B8%D0%B7%20%D0%B4%D0%B0%D0%BD%D0%BD%D1%8B%D1%85",
                    language="Русский",
                ),
            ],
        ),
    ]

    return AnalyzeResponse(
        target_role=market_pulse.target_role,
        region_mode=market_pulse.region_mode,
        base_match_score=50.0,
        potential_match_score=84.5,
        total_roadmap_hours=sum(step.hours_required for step in roadmap),
        syllabus_xray=SyllabusXRay(
            matched_topics=[
                "Теория вероятностей и математическая статистика (проверка гипотез, распределения)",
                "Линейная алгебра и основы математического анализа",
                "Базовые запросы SELECT / JOIN в реляционных СУБД",
            ],
            outdated_topics=[
                "Ручной расчёт статистических критериев без применения программных пакетов",
            ],
            blind_spots=[
                "Оконные функции SQL (ROW_NUMBER, LAG/LEAD) и аналитические СУБД (ClickHouse)",
                "Библиотеки Python: Pandas, SciPy, Plotly",
                "Дизайн A/B-экспериментов и расчёт продуктовых метрик (Retention, LTV)",
                "BI-визуализация (Power BI / Apache Superset)",
            ],
        ),
        roi_roadmap=roadmap,
        market_pulse=market_pulse,
        bridge_project=BridgeProject(
            project_title="KZ E-Commerce Retention & A/B Lab — Продуктовая аналитика маркетплейса",
            concept_summary="Применение университетской матстатистики к реальным когортным данным e-commerce с помощью SQL и Pandas.",
            bridged_academic_skills=["Проверка статистических гипотез (t-тест, Манна-Уитни)", "SQL-агрегации"],
            new_market_skills=["SQL Window Functions", "Python (Pandas, SciPy)", "Когортный анализ"],
            tech_stack=["Python", "Pandas", "SciPy", "PostgreSQL", "Jupyter Notebook"],
            technical_specification=[
                "Рассчитать Retention Rate 1-го, 7-го и 30-го дня с помощью оконных функций SQL.",
                "Провести оценку результатов A/B-теста новой механики доставки с проверкой статистической значимости.",
                "Построить интерактивный отчёт с ключевыми воронками конверсии.",
            ],
            estimated_hours=24,
        ),
        resume_bullets=[
            ResumeBullet(
                academic_activity="Практикум по математической статистике: проверка статистических гипотез",
                xyz_bullet=(
                    "Проанализировал выборку из 50 000+ наблюдений с применением критериев Стьюдента и Манна-Уитни в Python (SciPy), "
                    "выявив статистически значимые факторы отклонений с уровнем достоверности 95% (p-value < 0.05)."
                ),
                highlighted_keywords=["Python", "SciPy", "Математическая статистика", "A/B-тестирование", "Проверка гипотез"],
            ),
        ],
    )
