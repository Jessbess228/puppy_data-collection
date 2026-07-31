"""PostgreSQL backend for puppy storage."""

from __future__ import annotations

import logging
from typing import Sequence

import psycopg
from psycopg.rows import dict_row

from puppy_data.db.schema import COLUMNS, FETCH_RANKED_SQL, TABLE_NAME, CleanPuppy

logger = logging.getLogger(__name__)

_CREATE_SQL = f"""
CREATE TABLE {TABLE_NAME} (
    id BIGINT PRIMARY KEY,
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
VALUES ({", ".join("%s" for _ in COLUMNS)})
"""


class PostgresPuppyStore:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._conn: psycopg.Connection | None = None

    def __enter__(self) -> PostgresPuppyStore:
        self._conn = psycopg.connect(self._database_url, row_factory=dict_row)
        logger.debug("Connected to PostgreSQL")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._conn is not None:
            if exc_type is None:
                self._conn.commit()
            else:
                self._conn.rollback()
            self._conn.close()
            self._conn = None
            logger.debug("Closed PostgreSQL connection")

    def _require_conn(self) -> psycopg.Connection:
        if self._conn is None:
            raise RuntimeError("PostgresPuppyStore must be used as a context manager")
        return self._conn

    def replace_all(self, rows: Sequence[CleanPuppy]) -> int:
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {TABLE_NAME}")
            cur.execute(_CREATE_SQL)

            values = [tuple(row[col] for col in COLUMNS) for row in rows]
            if values:
                cur.executemany(_INSERT_SQL, values)
        conn.commit()
        logger.info("Replaced %s rows in PostgreSQL %s", len(rows), TABLE_NAME)
        return len(rows)

    def fetch_ranked(self) -> list[dict]:
        conn = self._require_conn()
        with conn.cursor() as cur:
            cur.execute(FETCH_RANKED_SQL)
            return list(cur.fetchall())
