# Puppy Data Collection

Installable Python package that fetches dog breed images and metadata from
[The Dog API](https://thedogapi.com), stores results in SQLite or
PostgreSQL, and exports CSV/XLSX.

This uses public breed/image data.

## Layout

```
src/puppy_data/     # CLI ETL package
  cli.py            # argparse + orchestration
  fetcher.py        # The Dog API images/search → raw JSON
  processor.py      # clean + export path
  db/               # pluggable SQLite / Postgres stores (CLI)
config/             # Django project settings
dogs/               # Django app: ORM model, API, interval fetcher
manage.py           # Django entrypoint
main.py             # thin CLI shim (backward compatible)
data_files/         # runtime outputs (including Django SQLite)
```

## Django API (portfolio search)

Serves searchable JSON for the Website portfolio on port **8080**.

```bash
source .venv/bin/activate
pip install -e .
python manage.py migrate
python manage.py runserver 8080
```

Endpoints:

- `GET /api/puppies/` — filters: `name`, `size`, `breed_group`, `q`, `min_lifespan`, `max_lifespan`. Same breed name is returned once.
- `GET /api/puppies/filters/` — distinct sizes/groups plus `lifespan_min` / `lifespan_max` for the range slider

On startup (and every `FETCH_INTERVAL_SECONDS`, default 3600), a background job fetches from The Dog API and **upserts** into SQLite via the Django ORM so history accumulates. Upsert is keyed by breed name, not image id, so a later photo of Affenpinscher updates the existing row.

Existing same-name extras (from before that change) stay in SQLite until you delete them:

```bash
python manage.py dedupe_puppies          # report only
python manage.py dedupe_puppies --apply  # delete extras, keep the photo row
```

One-shot seed without the server:

```bash
python manage.py fetch_puppies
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

`MAX_PUPPIES` in `src/puppy_data/config.py` controls how many profiles to fetch per `images/search` request. If `images/search` returns no breed metadata, the fetcher falls back to `/v1/breeds`.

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
