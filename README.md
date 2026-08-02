# Movie Intelligence Backend

A personal movie backend: your own ratings CSV, enriched with [TMDB](https://www.themoviedb.org/) metadata (genres, director, cast, runtime), loaded into a normalized SQLite database, with a CLI to report statistics on your taste.

This is the backend + statistics layer only — no dashboard, API server, or AI features yet (see [Out of scope](#out-of-scope)). It's also an architecture/design practice project, built one module at a time with a strict single-responsibility-per-file layout.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # or requirements.txt if you don't need tests
cp .env.example .env
```

Edit `.env` and set `TMDB_API_KEY` to your own **API Read Access Token** (v4 auth — the long JWT string) from your [TMDB API settings](https://www.themoviedb.org/settings/api) page (free to obtain). Do not use the short "API Key (v3 auth)" — it won't work, since requests authenticate with a Bearer token now. `.env` is gitignored and never committed.

> **Note:** an earlier version of this project had a TMDB key hardcoded directly in source and committed to git history. That key should be treated as compromised — rotate it on TMDB's site — and only the key in your local `.env` should be used going forward.

## Repo structure

| File | Responsibility |
|---|---|
| `src/config.py` | Loads `.env`, exposes `TMDB_API_KEY` / `DB_PATH` |
| `src/ingest.py` | Reads the source CSV, extracts only title + rating |
| `src/matching.py` | Scores TMDB search candidates against a title, no network calls |
| `src/tmdb.py` | TMDB API wrapper — search + fetch details/credits |
| `src/db.py` | SQLite schema + all read/write helpers |
| `src/db_init.py` | CLI: create/reset the database schema |
| `src/main.py` | CLI: orchestrates ingest → match → enrich → load |
| `src/stats.py` | CLI: prints a statistics report from the database |
| `data/my_movies.csv` | Your real ratings data (gitignored, not committed) |
| `data/sandbox.csv` | Small tracked fixture used for pipeline verification |
| `tests/` | Unit tests for the pure-logic modules (`ingest`, `matching`) |

## Data format

Only two columns matter from `my_movies.csv`: the title column (header `" movie"`) and the rating column (header `"grade"`). Every other column (genre flags, watch count, the CSV's own director/year) is ignored — all real metadata is fetched from TMDB, not read from the CSV. Ratings are stored as-is on a 0–12 scale; this code never rescales them.

## Workflow

```bash
# 1. Create the database schema (only needed once, or after --reset)
python -m src.db_init

# 2. Ingest, match, enrich, and load your ratings
python -m src.main

# 3. See what it found
python -m src.stats

# 4. Build the interactive dashboard
python -m src.export --build
```

`python -m src.main` reads `data/my_movies.csv` by default, searches TMDB for each title, scores the candidates (`src/matching.py`), and either:
- loads the movie + genres + director + top-billed cast into `data/movies.db` (score ≥ threshold), logging it to `data/matched_log.csv`, or
- queues it in `data/review_queue.csv` for manual review (score below threshold, or no TMDB match at all), along with TMDB's best guess for context.

### Re-running (idempotency)

Re-running `python -m src.main` is safe: rows already recorded in `matched_log.csv` or `review_queue.csv` are skipped automatically. Useful flags:

| Flag | Effect |
|---|---|
| `--limit N` | Only process the first N unprocessed rows (useful for a quick test before a full run) |
| `--force` | Ignore the logs and reprocess every row |
| `--retry-review-queue` | Re-run only the rows currently stuck in `review_queue.csv` (e.g. after fixing a typo in the source CSV) |
| `--threshold FLOAT` | Override the match confidence threshold (default `0.72`) |
| `--top-cast N` | Number of top-billed cast members to store per movie (default `10`) |
| `--dry-run` | Run matching/fetching but write nothing to disk |

## Dashboard

`python -m src.export` reads `data/movies.db` (and `data/matched_log.csv`, if present) and writes `data/dashboard.json`. Add `--build` to also produce `dashboard/dashboard.html` — a single self-contained file (no server, no network calls) with a searchable/sortable movie table, rating/genre/decade charts, director and actor leaderboards, and a "Data health" panel that surfaces duplicate entries and likely-wrong TMDB matches instead of silently averaging over them.

Re-run `python -m src.export --build` any time `movies.db` changes — the dashboard is a static snapshot, not a live view. `dashboard/template.html` is the editable source; `dashboard/dashboard.html` and `data/dashboard.json` are generated (gitignored, since they embed your personal ratings).

## Matching / confidence design

TMDB search often returns several same- or similar-titled results. `src/matching.py` scores every candidate by string similarity (`difflib.SequenceMatcher`) against your CSV title, with a popularity tiebreak among near-equal scores. A candidate is auto-accepted only if it scores at or above `CONFIDENCE_THRESHOLD` (`0.72`); otherwise the row goes to `review_queue.csv` instead of silently taking the wrong movie.

## Database schema

```
movies ──┬── movie_genres ── genres
         ├── movie_directors ── people
         └── movie_cast ─────── people
```

- `movies(id, tmdb_id, title, release_year, runtime, user_rating)`
- `genres(id, tmdb_genre_id, name)`
- `people(id, tmdb_person_id, name)`
- `movie_genres(movie_id, genre_id)`
- `movie_directors(movie_id, person_id)`
- `movie_cast(movie_id, person_id, role)`

`tmdb_id` / `tmdb_genre_id` / `tmdb_person_id` are the dedup keys that make reruns idempotent — matching on title alone is fragile against re-releases and spelling variants.

## Testing

```bash
pip install -r requirements-dev.txt
pytest
```

Unit tests cover the pure-logic modules (`ingest.py`, `matching.py`) — no network calls in the test suite. To verify the full pipeline end-to-end without touching real data or making many API calls, run it against the small tracked fixture:

```bash
python -m src.db_init --reset
python -m src.main --input data/sandbox.csv
python -m src.stats
```

## Out of scope

This pass deliberately stops at backend + statistics. Not built (yet):
- A parallel pipeline for `data/my_series.csv` (TV series) — parked, not ingested
- Dashboard / web frontend / FastAPI server
- AI/LLM features — taste analysis, recommendations, natural-language querying
- Additional metadata sources (Wikidata, OMDb, Letterboxd, etc.)
- Collections/franchises, awards, budget/revenue, streaming availability
- Rescaling the 0–12 rating scale (left to the user, deliberately untouched here)
