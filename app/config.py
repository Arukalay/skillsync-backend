"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    environment: str = os.getenv("ENVIRONMENT", "dev")
    database_url: str = os.getenv("DATABASE_URL", "sqlite+aiosqlite:///./skillsync.db")
    ai_api_key: str = os.getenv("AI_API_KEY", "your_api_key_here")
    cache_file_path: str = os.getenv("CACHE_FILE_PATH", "cache.json")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")

    # PDF validation constraints
    max_pdf_size_bytes: int = 10 * 1024 * 1024  # 10 MB
    min_extracted_chars: int = 100
    max_extracted_chars: int = 15_000


settings = Settings()
