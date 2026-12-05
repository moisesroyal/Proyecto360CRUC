"""Motor y sesiones de SQLAlchemy."""
from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import settings

_pg_options = os.getenv("PGOPTIONS", "").strip()
_statement_timeout = f"-c statement_timeout={settings.db_statement_timeout_ms}"
_connect_args = {
    "options": f"{_pg_options} {_statement_timeout}".strip()
} if _pg_options or settings.db_statement_timeout_ms else {}

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=settings.db_pool_size,
    max_overflow=settings.db_max_overflow,
    pool_timeout=settings.db_pool_timeout,
    pool_recycle=settings.db_pool_recycle,
    connect_args=_connect_args,
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
