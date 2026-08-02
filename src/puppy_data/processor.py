"""Persist cleaned dog data from The Dog API raw JSON."""

from __future__ import annotations

import json
import logging
from typing import Any

import pandas as pd

from puppy_data.config import RAW_JSON_PATH
from puppy_data.db import CleanPuppy, get_store
from puppy_data.exporter import export_dataframe

logger = logging.getLogger(__name__)


def process_data(
    export_formats: set[str] | None = None,
    database_url: str | None = None,
) -> bool:
    """Load raw JSON, persist into the configured DB, and export CSV/XLSX."""
    if export_formats is None:
        export_formats = {"csv"}

    try:
        with open(RAW_JSON_PATH, "r", encoding="utf-8") as f:
            raw_puppies: list[dict[str, Any]] = json.load(f)
    except FileNotFoundError:
        logger.error(
            "%s not found. Make sure the Dog API fetch has run first.",
            RAW_JSON_PATH,
        )
        return False
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in %s: %s", RAW_JSON_PATH, e)
        return False

    cleaned: list[CleanPuppy] = []
    for item in raw_puppies:
        cleaned.append(
            CleanPuppy(
                id=item.get("id"),
                name=_display_value(item.get("name")),
                age=_display_value(item.get("age")),
                size=_display_value(item.get("size")),
                weight=_display_value(item.get("weight")),
                breeder=_display_value(item.get("breeder")),
                temperament=_display_value(item.get("temperament")),
                first_photo_url=_display_value(item.get("first_photo_url")),
            )
        )

    with get_store(database_url) as store:
        store.replace_all(cleaned)
        rows = store.fetch_all()

    df = pd.DataFrame(rows)
    written = export_dataframe(df, formats=export_formats)
    logger.info(
        "Successfully processed %s dogs and saved to %s",
        len(cleaned),
        ", ".join(written),
    )
    return True


def _display_value(v: Any) -> str:
    """Normalize empty/missing values to 'n/a' for storage and export."""
    return v if (v is not None and str(v).strip() != "") else "n/a"
