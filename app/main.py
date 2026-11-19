"""FastAPI entrypoint for SkillSync AI (Backend Part 2)."""
from __future__ import annotations
from app.services.ai_engine import AIEngineError
import hashlib
import json
import logging
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database.db_repository import fetch_market_pulse
from app.exceptions import SkillSyncPDFError
from app.schemas import AnalyzeResponse
from app.services.ai_engine import generate_ai_analysis
from app.services.pdf_parser import validate_and_extract_pdf_text

# Настройка структурированного логирования производительности
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("skillsync.api")

app = FastAPI(
    title="SkillSync AI Backend",
    description=(
        "Инфраструктурное API хакатон-проекта SkillSync AI: парсинг PDF-силлабусов, "
        "аналитика рынка труда с SQL-слоем и fallback, SHA-256 кэширование и ИИ-анализ 6 фич."
    ),
    version="1.0.0",
)

# Разрешаем CORS для бесшовной интеграции с фронтендом на хакатоне
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CACHE_PATH = Path(settings.cache_file_path)


@app.exception_handler(SkillSyncPDFError)
async def pdf_exception_handler(request: Request, exc: SkillSyncPDFError) -> JSONResponse:
    """Глобальный обработчик ошибок валидации и чтения PDF (HTTP 400)."""
    logger.warning(
        "Ошибка валидации PDF [%s] при запросе %s: %s",
        exc.error_code,
        request.url.path,
        exc.message,
    )
    return JSONResponse(
        status_code=400,
        content={
            "detail": exc.message,
            "error_code": exc.error_code,
        },
    )
@app.exception_handler(AIEngineError)
async def ai_exception_handler(request: Request, exc: AIEngineError) -> JSONResponse:
    logger.error("AI Engine failed: %s", exc)
    return JSONResponse(status_code=502, content={"detail": "AI-сервис временно недоступен", "error_code": "AI_ENGINE_ERROR"})


@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc), "error_code": "BAD_INPUT"})


def _compute_cache_key(file_bytes: bytes, target_role: str, region_mode: str) -> str:
    """Вычисляет детерминированный SHA-256 ключ кэша от (file_bytes + target_role + region_mode)."""
    hasher = hashlib.sha256()
    hasher.update(file_bytes)
    hasher.update(b"::")
    hasher.update(target_role.strip().lower().encode("utf-8"))
    hasher.update(b"::")
    hasher.update(region_mode.strip().lower().encode("utf-8"))
    return hasher.hexdigest()


def _read_from_cache(cache_key: str) -> AnalyzeResponse | None:
    """Читает и валидирует закэшированный ответ из локального cache.json."""
    if not CACHE_PATH.exists():
        return None
    try:
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            cache_store: dict = json.load(f)
        cached_payload = cache_store.get(cache_key)
        if cached_payload is None:
            return None
        return AnalyzeResponse.model_validate(cached_payload)
    except Exception as exc:
        logger.warning("Не удалось прочитать запись из %s: %s", CACHE_PATH, exc)
        return None


def _write_to_cache(cache_key: str, response_obj: AnalyzeResponse) -> None:
    """Сохраняет результат анализа в локальный cache.json."""
    cache_store: dict = {}
    if CACHE_PATH.exists():
        try:
            with open(CACHE_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    cache_store = loaded
        except Exception as exc:
            logger.warning("Повреждённый %s будет перезаписан: %s", CACHE_PATH, exc)

    cache_store[cache_key] = response_obj.model_dump(mode="json")
    try:
        with open(CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache_store, f, indent=2, ensure_ascii=False)
    except Exception as exc:
        logger.error("Ошибка записи в кэш-файл %s: %s", CACHE_PATH, exc)


@app.get("/health", tags=["System"])
async def health_check() -> dict[str, str]:
    """Проверка доступности сервиса."""
    return {
        "status": "ok",
        "service": "SkillSync AI Backend",
        "environment": settings.environment,
    }


@app.post("/api/analyze", response_model=AnalyzeResponse, tags=["Analysis"])
async def analyze_syllabus(
    file: UploadFile = File(..., description="PDF-файл учебного силлабуса (до 10 МБ)"),
    target_role: str = Form(
        default="backend",
        description="Целевая IT-роль: backend, frontend или data_analyst",
    ),
    region_mode: Literal["local", "remote"] = Form(
        default="local",
        description="Режим региона: local (рынок Казахстана) или remote (удалённая работа)",
    ),
) -> AnalyzeResponse:
    """Анализирует PDF-силлабус студента и возвращает полный отчёт по 6 фичам SkillSync AI."""
    total_start = time.perf_counter()

    # Этап 1: Чтение байтов загруженного файла
    t0 = time.perf_counter()
    file_bytes = await file.read()
    read_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        "Этап 1 [Чтение UploadFile]: файл='%s', размер=%d байт, время=%.2f мс",
        file.filename,
        len(file_bytes),
        read_ms,
    )

    # Этап 2: Проверка SHA-256 кэша
    t0 = time.perf_counter()
    cache_key = _compute_cache_key(
        file_bytes=file_bytes,
        target_role=target_role,
        region_mode=region_mode,
    )
    cached_response = _read_from_cache(cache_key)
    cache_lookup_ms = (time.perf_counter() - t0) * 1000

    if cached_response is not None:
        total_ms = (time.perf_counter() - total_start) * 1000
        logger.info(
            "CACHE HIT [sha256=%s...]: проверка кэша=%.2f мс | общее время=%.2f мс",
            cache_key[:12],
            cache_lookup_ms,
            total_ms,
        )
        return cached_response

    logger.info(
        "CACHE MISS [sha256=%s...]: проверка кэша=%.2f мс",
        cache_key[:12],
        cache_lookup_ms,
    )

    # Этап 3: Валидация и извлечение текста PDF в памяти (PyMuPDF)
    t0 = time.perf_counter()
    syllabus_text = validate_and_extract_pdf_text(
        file_bytes=file_bytes,
        content_type=file.content_type,
    )
    pdf_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        "Этап 3 [Парсинг PDF]: извлечено=%d символов, время=%.2f мс",
        len(syllabus_text),
        pdf_ms,
    )

    # Этап 4: Получение рыночной аналитики из SQL-БД (с fallback на JSON)
    t0 = time.perf_counter()
    market_pulse = await fetch_market_pulse(
        target_role=target_role,
        region_mode=region_mode,
    )
    db_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        "Этап 4 [MarketPulse БД]: источник='%s', вакансий=%d, время=%.2f мс",
        market_pulse.data_source,
        market_pulse.total_vacancies,
        db_ms,
    )

    # Этап 5: Генерация ИИ-анализа по всем 6 фичам
    t0 = time.perf_counter()
    analysis_result = await generate_ai_analysis(
        syllabus_text=syllabus_text,
        market_pulse=market_pulse,
        target_role=target_role,
        region_mode=region_mode,
    )
    ai_ms = (time.perf_counter() - t0) * 1000
    logger.info(
        "Этап 5 [AI Engine]: role='%s', region='%s', время=%.2f мс",
        analysis_result.target_role,
        analysis_result.region_mode,
        ai_ms,
    )

    # Этап 6: Сохранение результата в cache.json
    t0 = time.perf_counter()
    _write_to_cache(cache_key=cache_key, response_obj=analysis_result)
    cache_write_ms = (time.perf_counter() - t0) * 1000

    total_ms = (time.perf_counter() - total_start) * 1000
    logger.info(
        "Этап 6 [Запись кэша]: %.2f мс | ИТОГО /api/analyze завершён за %.2f мс",
        cache_write_ms,
        total_ms,
    )

    return analysis_result
