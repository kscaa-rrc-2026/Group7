from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from sqlalchemy import create_engine, inspect

import database
from models import Base


def test_init_db_is_safe_for_concurrent_calls(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / "concurrent_startup.db"
    test_engine = create_engine(f"sqlite:///{database_path}", future=True)
    monkeypatch.setattr(database, "engine", test_engine)
    monkeypatch.setattr(database, "DATABASE_URL", f"sqlite:///{database_path}")
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "_INITIALIZED", False)

    with ThreadPoolExecutor(max_workers=8) as executor:
        list(executor.map(lambda _: database.init_db(), range(24)))

    assert set(Base.metadata.tables).issubset(set(inspect(test_engine).get_table_names()))
