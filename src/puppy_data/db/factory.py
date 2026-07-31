"""Factory for selecting a puppy storage backend from a database URL."""

from __future__ import annotations

import logging
import os
from urllib.parse import unquote, urlparse

from puppy_data.config import DEFAULT_SQLITE_PATH
from puppy_data.db.protocol import PuppyStore
from puppy_data.db.sqlite_store import SqlitePuppyStore

logger = logging.getLogger(__name__)

_DEFAULT_SQLITE = str(DEFAULT_SQLITE_PATH)


def get_store(database_url: str | None = None) -> PuppyStore:
    """Return a PuppyStore for the given URL (or DATABASE_URL / SQLite default)."""
    url = (database_url or os.environ.get("DATABASE_URL") or "").strip()

    if not url:
        logger.info("Using SQLite store at %s", _DEFAULT_SQLITE)
        return SqlitePuppyStore(_DEFAULT_SQLITE)

    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()

    if scheme in ("", "sqlite"):
        path = _sqlite_path_from_url(url, parsed)
        logger.info("Using SQLite store at %s", path)
        return SqlitePuppyStore(path)

    if scheme in ("postgresql", "postgres"):
        from puppy_data.db.postgres_store import PostgresPuppyStore

        logger.info("Using PostgreSQL store")
        return PostgresPuppyStore(url)

    raise ValueError(
        f"Unsupported database URL scheme '{scheme}'. "
        "Use sqlite:///path or postgresql://..."
    )


def _sqlite_path_from_url(url: str, parsed) -> str:
    """Resolve a filesystem path from a sqlite URL or bare path."""
    if "://" not in url:
        return url

    if parsed.path:
        path = unquote(parsed.path)
        if url.startswith("sqlite:///") and not url.startswith("sqlite:////"):
            return path.lstrip("/") or _DEFAULT_SQLITE
        return path

    return _DEFAULT_SQLITE
