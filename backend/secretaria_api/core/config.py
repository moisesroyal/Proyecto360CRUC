"""Configuración central del backend.

Lee variables de entorno (o el archivo .env de la raíz) usando python-dotenv.
No depende de pydantic-settings para mantener el entorno mínimo.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


def _env(name: str, default: str) -> str:
    return os.getenv(name, default)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_list(name: str, default: str) -> list[str]:
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = _env("APP_NAME", "Secretaría Virtual Académica CRUC Coclé")
    app_version: str = _env("APP_VERSION", "1.0.0")
    environment: str = _env("ENVIRONMENT", "development")
    debug: bool = _env("DEBUG", "true").lower() in {"1", "true", "yes", "on"}

    database_url: str = _env(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:postgres@localhost:5432/secretaria_virtual",
    )
    secret_key: str = _env("SECRET_KEY", "cambia-esta-clave-en-produccion-360")
    access_token_expire_minutes: int = _env_int("ACCESS_TOKEN_EXPIRE_MINUTES", 480)
    password_reset_expire_minutes: int = _env_int("PASSWORD_RESET_EXPIRE_MINUTES", 15)
    password_reset_demo: bool = _env("PASSWORD_RESET_DEMO", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    max_credits_default: int = _env_int("MAX_CREDITS_DEFAULT", 24)
    matricula_fee: float = _env_float("MATRICULA_FEE", 150.0)

    db_pool_size: int = _env_int("DB_POOL_SIZE", 10)
    db_max_overflow: int = _env_int("DB_MAX_OVERFLOW", 30)
    db_pool_timeout: int = _env_int("DB_POOL_TIMEOUT", 30)
    db_pool_recycle: int = _env_int("DB_POOL_RECYCLE", 1800)
    db_statement_timeout_ms: int = _env_int("DB_STATEMENT_TIMEOUT_MS", 30000)

    rate_limit_enabled: bool = _env("RATE_LIMIT_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    rate_limit_per_minute: int = _env_int("RATE_LIMIT_PER_MINUTE", 600)

    load_test_enabled: bool = _env("LOAD_TEST_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    load_test_max_students: int = _env_int("LOAD_TEST_MAX_STUDENTS", 200)

    cors_origins: list[str] = field(
        default_factory=lambda: _env_list(
            "CORS_ORIGINS",
            "http://localhost:8080,http://127.0.0.1:8080,http://localhost:8000",
        )
    )

    seed_admin_name: str = _env("SEED_ADMIN_NAME", "Dr. Carlos Mendoza")
    seed_admin_email: str = _env("SEED_ADMIN_EMAIL", "admin@universidad.edu.pa")
    seed_admin_cedula: str = _env("SEED_ADMIN_CEDULA", "ADMIN-01")
    seed_admin_password: str = _env("SEED_ADMIN_PASSWORD", "password123")

    seed_student_name: str = _env("SEED_STUDENT_NAME", "Ana Rodríguez")
    seed_student_email: str = _env("SEED_STUDENT_EMAIL", "estudiante@universidad.edu.pa")
    seed_student_cedula: str = _env("SEED_STUDENT_CEDULA", "8-888-8888")
    seed_student_password: str = _env("SEED_STUDENT_PASSWORD", "password123")


settings = Settings()
