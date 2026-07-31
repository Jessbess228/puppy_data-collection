"""Shared paths, defaults, and logging setup."""

from __future__ import annotations

import logging
from pathlib import Path

# Runtime outputs are written relative to the process working directory.
DATA_DIR = Path("data_files")
RAW_JSON_PATH = DATA_DIR / "raw_data.json"
DEFAULT_SQLITE_PATH = DATA_DIR / "puppies.db"
CSV_FILENAME = "puppy_data.csv"
XLSX_FILENAME = "puppy_data.xlsx"

LOG_FORMAT = "%(levelname)s %(name)s: %(message)s"
#logging.WARNING for production, logging.INFO for development
LOG_LEVEL = logging.WARNING

SCRAPE_URL = (
    "https://www.gooddog.com/dachshund/denver-co"
    "?utm_source=google&utm_medium=cpc&utm_campaign=Dachshund"
    "&utm_adgroup=Dachshund_Puppies&utm_term=dachshund%20puppies"
    "&utm_content=&gad_source=1&gad_campaignid=6458769516"
    "&gbraid=0AAAAADBK4T4QsUCD3kfZsbHURo6Q5ElmR"
    "&gclid=Cj0KCQjw2_TQBhCnARIsAF3-Xhz0A0qOD0uRxy9uYy0HpDPlweryb0e8alMoby6O"
    "_Bim12kjsXO4_mUaAuyVEALw_wcB"
    "#results_type=puppies&gender=female"
)
MAX_PAGES = 1


def configure_logging(level: int = LOG_LEVEL) -> None:
    """Configure root logging once for CLI entry points."""
    logging.basicConfig(level=level, format=LOG_FORMAT)
