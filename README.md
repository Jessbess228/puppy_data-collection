# Puppy Data Collection

Installable Python package that scrapes GoodDog puppy listings, cleans and scores them, stores results in SQLite or PostgreSQL, and exports CSV/XLSX.

## Layout

```
src/puppy_data/     # application package
  cli.py            # argparse + orchestration
  scraper.py        # Playwright scrape → raw JSON
  processor.py      # parse, score, persist
  exporter.py       # CSV / XLSX export
  db/               # pluggable SQLite / Postgres stores
  config.py         # shared paths and defaults
main.py             # thin shim (backward compatible)
data_files/         # runtime outputs
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
python -m playwright install
```

Alternatively: `pip install -r requirements.txt` then `pip install -e .` so the package is importable.

## Run (SQLite, default)

```bash
puppy-data
# or
python -m puppy_data
# or
python main.py
```

Visible browser:

```bash
puppy-data play
# or
puppy-data --headed
```

Export Excel (or both formats):

```bash
puppy-data --export xlsx
puppy-data --export both
```

## Run with PostgreSQL (Docker)

```bash
docker compose up -d
cp .env.example .env
puppy-data --export both
```

`.env` sets `DATABASE_URL=postgresql://puppy:puppy@localhost:5432/puppies`. Override on the CLI:

```bash
puppy-data --database-url postgresql://puppy:puppy@localhost:5432/puppies
```

Leave `DATABASE_URL` unset to keep using local SQLite (`data_files/puppies.db`).
