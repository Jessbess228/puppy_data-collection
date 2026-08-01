# Puppy Data Collection

Installable Python package that fetches dog breed images and metadata from
[The Dog API](https://thedogapi.com), scores them, stores results in SQLite or
PostgreSQL, and exports CSV/XLSX.

This uses public breed/image data (not shelter adoption listings).

## Layout

```
src/puppy_data/     # application package
  cli.py            # argparse + orchestration
  fetcher.py        # The Dog API images/search → raw JSON
  processor.py      # score + persist
  exporter.py       # CSV / XLSX export
  db/               # pluggable SQLite / Postgres stores
  config.py         # shared paths and defaults
main.py             # thin shim (backward compatible)
data_files/         # runtime outputs
```

## Setup

1. Get a free API key at https://thedogapi.com
2. Install and configure:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
# Set THE_DOG_API_KEY in .env
```

## Run (SQLite, default)

```bash
puppy-data
# or
python -m puppy_data
# or
python main.py
```

Export Excel (or both formats):

```bash
puppy-data --export xlsx
puppy-data --export both
```

`MAX_PUPPIES` in `src/puppy_data/config.py` controls how many profiles to fetch (max 25 per `images/search` request with an API key). If `images/search` returns no breed metadata, the fetcher falls back to `/v1/breeds`.

## Run with PostgreSQL (Docker)

```bash
docker compose up -d
cp .env.example .env
# Set THE_DOG_API_KEY; optionally set DATABASE_URL
puppy-data --export both
```

`.env` can set:

- `THE_DOG_API_KEY` (required)
- `LOG_LEVEL` (`DEBUG`, `INFO`, `WARNING`, `ERROR`; default `INFO`)
- `DATABASE_URL` (optional; default local SQLite)

```bash
puppy-data --database-url postgresql://puppy:puppy@localhost:5432/puppies
```
