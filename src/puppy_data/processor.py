"""Score and persist cleaned dog data from The Dog API raw JSON."""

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
    """Load raw JSON, score into the configured DB, and export CSV/XLSX."""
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
        fields = {
            "name": item.get("name"),
            "age": item.get("age"),
            "color": item.get("color"),
            "size": item.get("size"),
            "weight": item.get("weight"),
            "coat": item.get("coat"),
            "breeder": item.get("breeder"),
        }
        score = calculate_score(fields)

        cleaned.append(
            CleanPuppy(
                id=item.get("id"),
                name=_display_value(fields.get("name")),
                age=_display_value(fields.get("age")),
                color=_display_value(fields.get("color")),
                size=_display_value(fields.get("size")),
                weight=_display_value(fields.get("weight")),
                coat=_display_value(fields.get("coat")),
                breeder=_display_value(fields.get("breeder")),
                match_score=score,
                first_photo_url=_display_value(item.get("first_photo_url")),
            )
        )

    with get_store(database_url) as store:
        store.replace_all(cleaned)
        rows = store.fetch_ranked()

    df = pd.DataFrame(rows)
    written = export_dataframe(df, formats=export_formats)
    logger.info(
        "Successfully processed %s dogs and saved to %s",
        len(cleaned),
        ", ".join(written),
    )
    return True


def calculate_score(puppy_data: dict[str, str | None]) -> int:
    """Calculate rating score out of 3 from breed metadata."""
    score = 0

    size = (puppy_data.get("size") or "").lower()
    if "miniature" in size or "small" in size:
        score += 1

    # Color is usually missing; fall back to name/group text in breeder/coat fields.
    haystack = " ".join(
        filter(
            None,
            [
                puppy_data.get("color"),
                puppy_data.get("name"),
                puppy_data.get("breeder"),
                puppy_data.get("coat"),
            ],
        )
    ).lower()
    preferred_colors = ("dapple", "beige", "cream", "white", "yellow", "tan", "blond")
    if any(token in haystack for token in preferred_colors):
        score += 1

    coat = (puppy_data.get("coat") or "").lower()
    if "long" in coat or "longhair" in coat or "long hair" in coat:
        score += 1

    return score


def _display_value(v: Any) -> str:
    """Normalize empty/missing values to 'n/a' for storage and export."""
    return v if (v is not None and str(v).strip() != "") else "n/a"
