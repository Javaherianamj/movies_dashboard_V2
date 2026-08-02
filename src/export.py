import argparse
import csv
import json
import os
from datetime import datetime, timezone

from src import config, db

MATCHED_LOG_PATH = "data/matched_log.csv"
TEMPLATE_PATH = "dashboard/template.html"
DASHBOARD_JSON_PATH = "data/dashboard.json"
DASHBOARD_HTML_PATH = "dashboard/dashboard.html"
DATA_SENTINEL = "/*__MOVIE_DATA__*/"


def _load_matched_log_by_tmdb_id(path):
    """Map tmdb_id -> list of {source_title, rating, score} rows from matched_log.csv.

    A movie can appear more than once in the log (duplicate CSV entries that
    upsert_movie collapsed into one DB row) — every log row is kept so the
    dashboard can surface those collisions instead of hiding them.
    """
    if not os.path.exists(path):
        print(f"[export] warning: {path} not found — source_title/match_score/dupes will be omitted")
        return {}

    by_tmdb_id = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            tmdb_id = row.get("tmdb_id")
            if not tmdb_id:
                continue
            rating = row.get("rating")
            by_tmdb_id.setdefault(tmdb_id, []).append({
                "source_title": row.get("title"),
                "rating": int(rating) if rating and rating.isdigit() else None,
                "score": float(row["score"]) if row.get("score") else None,
            })
    return by_tmdb_id


def build_payload(conn, matched_log_path=MATCHED_LOG_PATH):
    log_by_id = _load_matched_log_by_tmdb_id(matched_log_path)

    movies_rows = conn.execute(
        "SELECT id, tmdb_id, title, release_year, runtime, user_rating FROM movies"
    ).fetchall()

    genres_by_movie = {}
    for movie_id, name in conn.execute(
        "SELECT mg.movie_id, g.name FROM movie_genres mg JOIN genres g ON g.id = mg.genre_id"
    ).fetchall():
        genres_by_movie.setdefault(movie_id, []).append(name)

    directors_by_movie = {}
    for movie_id, name in conn.execute(
        "SELECT md.movie_id, p.name FROM movie_directors md JOIN people p ON p.id = md.person_id"
    ).fetchall():
        directors_by_movie.setdefault(movie_id, []).append(name)

    cast_by_movie = {}
    for movie_id, name in conn.execute(
        "SELECT mc.movie_id, p.name FROM movie_cast mc JOIN people p ON p.id = mc.person_id ORDER BY mc.rowid"
    ).fetchall():
        cast_by_movie.setdefault(movie_id, []).append(name)

    movies = []
    rated_count = 0
    for movie_id, tmdb_id, title, year, runtime, rating in movies_rows:
        runtime = runtime or None  # 0 is not a real runtime — treat as missing
        if rating is not None:
            rated_count += 1

        genres = genres_by_movie.get(movie_id, [])
        directors = directors_by_movie.get(movie_id, [])
        cast = cast_by_movie.get(movie_id, [])

        log_entries = log_by_id.get(str(tmdb_id), [])
        primary = log_entries[0] if log_entries else None
        dupes = [
            {"source_title": e["source_title"], "rating": e["rating"]}
            for e in log_entries[1:]
        ]

        flags = []
        if year is None:
            flags.append("no_year")
        if runtime is None:
            flags.append("no_runtime")
        if rating is None:
            flags.append("no_rating")
        elif rating < 1 or rating > 10:
            flags.append("rating_out_of_range")
        if not genres:
            flags.append("no_genre")
        if not directors:
            flags.append("no_director")
        if not cast:
            flags.append("no_cast")
        if dupes:
            flags.append("duplicate_entry")

        movie = {
            "id": tmdb_id,
            "title": title,
            "year": year,
            "runtime": runtime,
            "rating": rating,
            "genres": genres,
            "directors": directors,
            "cast": cast,
            "source_title": primary["source_title"] if primary else None,
            "match_score": primary["score"] if primary else None,
            "flags": flags,
        }
        if dupes:
            movie["dupes"] = dupes
        movies.append(movie)

    people_count = conn.execute("SELECT COUNT(*) FROM people").fetchone()[0]
    genres_count = conn.execute("SELECT COUNT(*) FROM genres").fetchone()[0]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "totals": {
            "movies": len(movies),
            "rated": rated_count,
            "unrated": len(movies) - rated_count,
            "genres": genres_count,
            "people": people_count,
        },
        "movies": movies,
    }


def write_json(payload, path=DASHBOARD_JSON_PATH):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, separators=(",", ":"), ensure_ascii=False)
    return path


def build_dashboard_html(payload, template_path=TEMPLATE_PATH, output_path=DASHBOARD_HTML_PATH):
    with open(template_path, encoding="utf-8") as f:
        template = f.read()

    if DATA_SENTINEL not in template:
        raise RuntimeError(f"{template_path} is missing the {DATA_SENTINEL} sentinel")

    data_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    data_json = data_json.replace("</", "<\\/")  # safe to embed inside a <script> tag

    html = template.replace(DATA_SENTINEL, data_json)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)
    return output_path


def run_export(db_path, build, matched_log_path):
    conn = db.get_connection(db_path or config.DB_PATH)
    payload = build_payload(conn, matched_log_path)
    conn.close()

    json_path = write_json(payload)
    print(f"Wrote {json_path} ({payload['totals']['movies']} movies, "
          f"{payload['totals']['rated']} rated, {payload['totals']['unrated']} unrated)")

    if build:
        html_path = build_dashboard_html(payload)
        print(f"Wrote {html_path}")


def build_parser():
    parser = argparse.ArgumentParser(description="Export movies.db to JSON for the dashboard.")
    parser.add_argument("--db", default=None, help="Path to the SQLite database (default: config.DB_PATH)")
    parser.add_argument("--build", action="store_true",
                         help="Also build dashboard/dashboard.html from dashboard/template.html")
    parser.add_argument("--matched-log", default=MATCHED_LOG_PATH,
                         help="Path to matched_log.csv, for source_title/match_score/dupes (default: %(default)s)")
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    run_export(args.db, args.build, args.matched_log)
