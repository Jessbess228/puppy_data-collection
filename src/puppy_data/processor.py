"""Parse, score, and persist cleaned puppy data."""

from __future__ import annotations

import json
import logging
import re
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
    """Load raw JSON, clean into the configured DB, and export CSV/XLSX."""
    if export_formats is None:
        export_formats = {"csv"}

    try:
        with open(RAW_JSON_PATH, "r", encoding="utf-8") as f:
            raw_puppies: list[dict[str, Any]] = json.load(f)
    except FileNotFoundError:
        logger.error(
            "%s not found. Make sure the scraper has run first.",
            RAW_JSON_PATH,
        )
        return False
    except json.JSONDecodeError as e:
        logger.error("Invalid JSON in %s: %s", RAW_JSON_PATH, e)
        return False

    cleaned: list[CleanPuppy] = []
    for item in raw_puppies:
        parsed_fields = parse_raw_content(item.get("raw_content", ""))
        parsed_fields["weight"] = convert_weight_to_kg(parsed_fields.get("weight"))
        score = calculate_score(parsed_fields)

        cleaned.append(
            CleanPuppy(
                id=item.get("id"),
                name=_display_value(parsed_fields.get("name")),
                age=_display_value(parsed_fields.get("age")),
                color=_display_value(parsed_fields.get("color")),
                size=_display_value(parsed_fields.get("size")),
                weight=_display_value(parsed_fields.get("weight")),
                coat=_display_value(parsed_fields.get("coat")),
                breeder=_display_value(parsed_fields.get("breeder")),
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
        "Successfully processed %s puppies and saved to %s",
        len(cleaned),
        ", ".join(written),
    )
    return True


def parse_raw_content(raw_content: str | None) -> dict[str, str | None]:
    defaults: dict[str, str | None] = {
        "name": None,
        "age": None,
        "color": None,
        "size": "standard",
        "weight": None,
        "coat": None,
        "breeder": None,
    }

    if not raw_content:
        return defaults

    parts = [p.strip() for p in raw_content.split("|") if p.strip()]
    data = defaults.copy()

    for i, part in enumerate(parts):
        if part.lower() in ("male", "female"):
            if i - 1 >= 0:
                data["name"] = parts[i - 1]
            break

    if not data["name"] and len(parts) > 1:
        data["name"] = parts[1]
    if not data["name"] and len(parts) > 0:
        data["name"] = parts[0]

    age_match = re.search(r"(\d+)\s*weeks", raw_content, re.I)
    if age_match:
        data["age"] = f"{age_match.group(1)} weeks"

    lower_parts = [p.lower() for p in parts]
    for i, part in enumerate(lower_parts):
        if part == "color" and i + 1 < len(parts):
            data["color"] = parts[i + 1]
        if part == "size" and i + 1 < len(parts):
            data["size"] = parts[i + 1]
        if "expected adult weight" in part and i + 1 < len(parts):
            data["weight"] = parts[i + 1]
        if part == "coat type" and i + 1 < len(parts):
            data["coat"] = parts[i + 1]
        if part == "raised by" and i + 1 < len(parts):
            data["breeder"] = parts[i + 1]

    if data["size"] and data["size"].lower() == "miniature":
        data["size"] = "Miniature"

    missing_tokens = {"n/a", "na", "none", "-", "—", "?"}
    for k, v in list(data.items()):
        if isinstance(v, str) and v.strip().lower() in missing_tokens:
            data[k] = None

    return data


def convert_weight_to_kg(weight_str: str | None) -> str | None:
    """Convert weight text in pounds to kilograms.

    Returns a formatted string like '3.6 - 5.4 kg' or single value '4.5 kg'.
    """
    if not weight_str:
        return None

    nums = re.findall(r"(\d+(?:\.\d+)?)", weight_str)
    if not nums:
        return None

    try:
        lbs = [float(n) for n in nums]
    except ValueError:
        return None

    kgs = [n * 0.45359237 for n in lbs]
    if len(kgs) == 1:
        return f"{kgs[0]:.1f} kg"
    return f"{kgs[0]:.1f} - {kgs[1]:.1f} kg"


def calculate_score(puppy_data: dict[str, str | None]) -> int:
    """Calculate rating score out of 3."""
    score = 0

    size = (puppy_data.get("size") or "").lower()
    if "miniature" in size:
        score += 1

    color = (puppy_data.get("color") or "").lower()
    if "dapple" in color or "beige" in color or "cream" in color:
        score += 1

    coat = (puppy_data.get("coat") or "").lower()
    if "longhaired" in coat or "long hair" in coat:
        score += 1

    return score


def _display_value(v: Any) -> str:
    """Normalize empty/missing values to 'n/a' for storage and export."""
    return v if (v is not None and str(v).strip() != "") else "n/a"
