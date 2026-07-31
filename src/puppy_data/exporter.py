"""Export cleaned puppy data to CSV and/or XLSX."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Collection

import pandas as pd

from puppy_data.config import CSV_FILENAME, DATA_DIR, XLSX_FILENAME

logger = logging.getLogger(__name__)


def export_dataframe(
    df: pd.DataFrame,
    output_dir: str | Path = DATA_DIR,
    formats: Collection[str] | None = None,
) -> list[str]:
    """Write a DataFrame to CSV and/or XLSX. Returns paths written."""
    if formats is None:
        formats = {"csv"}

    normalized = {f.lower() for f in formats}
    if not normalized:
        raise ValueError("At least one export format is required")

    unknown = normalized - {"csv", "xlsx"}
    if unknown:
        raise ValueError(f"Unsupported export formats: {sorted(unknown)}")

    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    written: list[str] = []

    if "csv" in normalized:
        path = out / CSV_FILENAME
        df.to_csv(path, index=False, encoding="utf-8")
        written.append(str(path))
        logger.info("Exported %s rows to %s", len(df), path)

    if "xlsx" in normalized:
        path = out / XLSX_FILENAME
        df.to_excel(path, index=False, engine="openpyxl")
        written.append(str(path))
        logger.info("Exported %s rows to %s", len(df), path)

    return written
