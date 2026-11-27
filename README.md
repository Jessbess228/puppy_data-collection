# Puppy Data API

A small Go service that fetches breed profiles from The Dog API, stores one row
per breed name in SQLite, and serves the website's JSON API.

## Run locally

Install Go 1.23 or later, then configure the Dog API key:

```bash
cp .env.example .env
# Set THE_DOG_API_KEY in .env
go run ./cmd/puppyserver
```

The service listens at `http://localhost:8080` by default. It creates
`data_files/puppies.db`, starts a full breed-catalogue sync when it launches,
and refreshes the data once per day. The server remains available if an API
refresh fails; the last successfully saved rows stay in SQLite.

The `puppies` table uses a case-insensitive, trimmed breed name as its unique
key, so repeated photos or syncs update a breed instead of adding duplicate
rows.

## Website endpoints

- `GET /api/puppies/` — returns `{"count": ..., "results": [...]}`. Supports
  `name`, `size`, `breed_group`, `q`, `min_lifespan`, and `max_lifespan`.
- `GET /api/puppies/filters/` — returns distinct `sizes` and `breed_groups`,
  plus `lifespan_min` and `lifespan_max`.

Each result retains the website's existing fields: `id`, `name`, `age`, `size`,
`weight`, `breed_group`, `temperament`, `first_photo_url`, and `updated_at`.

## Configuration

Settings can be provided in `.env` or as environment variables. Environment
variables take precedence.

| Variable | Default | Purpose |
| --- | --- | --- |
| `THE_DOG_API_KEY` | (required for fetching) | The Dog API key |
| `HTTP_ADDR` | `:8080` | HTTP listen address |
| `DB_PATH` | `data_files/puppies.db` | The single SQLite database file |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated website origins |

Set `CORS_ALLOWED_ORIGINS` to the production website origin(s) when deploying.

## Build

```bash
go build ./cmd/puppyserver
```
