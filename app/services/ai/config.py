"""Настройки AI-движка. Читаются из переменных окружения при каждом вызове
get_settings(), поэтому в тестах их можно менять через monkeypatch."""
from __future__ import annotations

import os
from dataclasses import dataclass

try:  # .env необязателен
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass


@dataclass(frozen=True)
class Settings:
    provider: str
    gemini_api_key: str
    gemini_model: str
    openai_api_key: str
    openai_model: str
    temperature: float
    timeout_s: float
    max_retries: int
    max_syllabus_chars: int
    roi_cap: int
    roi_base_min: int
    roi_base_max: int


def get_settings() -> Settings:
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    if not provider:
        provider = "gemini" if gemini_key else "openai" if openai_key else "mock"
    return Settings(
        provider=provider,
        gemini_api_key=gemini_key,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        openai_api_key=openai_key,
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=float(os.getenv("LLM_TEMPERATURE", "0.3")),
        timeout_s=float(os.getenv("LLM_TIMEOUT_S", "60")),
        max_retries=max(1, int(os.getenv("LLM_MAX_RETRIES", "3"))),
        max_syllabus_chars=int(os.getenv("MAX_SYLLABUS_CHARS", "12000")),
        roi_cap=int(os.getenv("ROI_CAP", "96")),
        roi_base_min=int(os.getenv("ROI_BASE_MIN", "3")),
        roi_base_max=int(os.getenv("ROI_BASE_MAX", "80")),
    )
