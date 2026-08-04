"""
FORGE - Enterprise CDR (Content Disarm & Reconstruction) Engine
Configuration module for environment variables and settings.
"""

import os
from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "FORGE CDR Engine"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False

    # ClamAV Configuration
    CLAMD_UNIX_SOCKET: str = "/var/run/clamav/clamd.ctl"
    CLAMD_TCP_HOST: str = "localhost"
    CLAMD_TCP_PORT: int = 3310
    MAX_FILE_SIZE: int = 100 * 1024 * 1024  # 100 MB

    # Database Configuration
    DATABASE_URL: str = "postgresql://forge:forge_password@localhost:5432/forge_cdr"

    # Redis/Celery Configuration
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/0"

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
