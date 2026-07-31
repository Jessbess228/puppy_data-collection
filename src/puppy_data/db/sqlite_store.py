"""SQLite backend for puppy storage."""

from __future__ import annotations

import logging
import os
import sqlite3
from pathlib import Path
from typing import Sequence

from puppy_data.config import DEFAULT_SQLITE_PATH
from puppy_data.db.schema import (
    COLUMNS,
    FETCH_RANKED_SQL,
    TABLE_NAME,
    CleanPuppy,
)

logger = logging.getLogger(__name__)

_CREATE_SQL = f"""
CREATE TABLE {TABLE_NAME} (
    id INTEGER PRIMARY KEY,
    name TEXT,
    age TEXT,
    color TEXT,
    size TEXT,
    weight TEXT,
    coat TEXT,
    breeder TEXT,
    match_score INTEGER,
    first_photo_url TEXT
)
"""

_INSERT_SQL = f"""
INSERT INTO {TABLE_NAME} ({", ".join(COLUMNS)})
VALUES ({", ".join("?" for _ in COLUMNS)})
"""


class SqlitePuppyStore:
    def __init__(self, db_path: str | Path = DEFAULT_SQLITE_PATH) -> None:
        self._db_path = str(db_path)
        self._conn: sqlite3.Connection | None = None

    def __enter__(self) -> SqlitePuppyStore:
        os.makedirs(os.path.dirname(self._db_path) or ".", exist_ok=True)
        self._conn = sqlite3.connect(self._db_path)
        self._conn.row_factory = sqlite3.Row
        logger.debug("Connected to SQLite at %s", self._db_path)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._conn is not None:
            if exc_type is None:
                self._conn.commit()
            self._conn.close()
            self._conn = None
            logger.debug("Closed SQLite connection")

    def _require_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("SqlitePuppyStore must be used as a context manager")
        return self._conn

    def replace_all(self, rows: Sequence[CleanPuppy]) -> int:
        conn = self._require_conn()
        conn.execute(f"DROP TABLE IF EXISTS {TABLE_NAME}")
        conn.execute(_CREATE_SQL)

        values = [tuple(row[col] for col in COLUMNS) for row in rows]
        conn.executemany(_INSERT_SQL, values)
        conn.commit()
        logger.info("Replaced %s rows in SQLite %s", len(values), TABLE_NAME)
        return len(values)

    def fetch_ranked(self) -> list[dict]:
        conn = self._require_conn()
        cursor = conn.execute(FETCH_RANKED_SQL)
        return [dict(row) for row in cursor.fetchall()]
