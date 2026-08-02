"""Shared paths, defaults, and logging setup."""

from __future__ import annotations

import logging
import os
from pathlib import Path

# Runtime outputs are written relative to the process working directory.
DATA_DIR = Path("data_files")
RAW_JSON_PATH = DATA_DIR / "raw_data.json"
DEFAULT_SQLITE_PATH = DATA_DIR / "puppies.db"
CSV_FILENAME = "puppy_data.csv"
XLSX_FILENAME = "puppy_data.xlsx"

# The Dog API: max 25 images per request with an API key.
MAX_PUPPIES = int(os.getenv("MAX_PUPPIES", "6"))

# How often the Django API background job should re-fetch (seconds).
FETCH_INTERVAL_SECONDS = int(os.getenv("FETCH_INTERVAL_SECONDS", "3600"))


def configure_logging() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(levelname)s %(name)s: %(message)s",
    )
