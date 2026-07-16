from __future__ import annotations

import os
import time
from pathlib import Path
from threading import Lock

from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import DeclarativeBase, sessionmaker


BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DEFAULT_DB_PATH = DATA_DIR / "msme_cashflow.db"
DATABASE_URL = os.getenv("MSME_CASHFLOW_DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")


class Base(DeclarativeBase):
    """Base class for all ORM models."""


engine = create_engine(
    DATABASE_URL,
    future=True,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
_INIT_LOCK = Lock()
_INITIALIZED = False


def init_db() -> None:
    """Create the SQLite file and all declared tables."""
    global _INITIALIZED
    if _INITIALIZED:
        return
    if DATABASE_URL.startswith("sqlite:///"):
        DATA_DIR.mkdir(parents=True, exist_ok=True)

    from models import Base as ModelsBase  # Imported here to avoid circular import issues.

    with _INIT_LOCK:
        if _INITIALIZED:
            return
        for attempt in range(10):
            try:
                ModelsBase.metadata.create_all(bind=engine, checkfirst=True)
                _INITIALIZED = True
                return
            except OperationalError as exc:
                # Separate app processes can race between SQLite's existence check and CREATE TABLE.
                if "already exists" not in str(exc).lower() or attempt == 9:
                    raise
                time.sleep(0.05 * (attempt + 1))
