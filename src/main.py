import argparse
import csv
import os
from datetime import datetime, timezone

from src import db, ingest, matching, tmdb

DEFAULT_INPUT = "data/my_movies.csv"
MATCHED_LOG_PATH = "data/matched_log.csv"
REVIEW_QUEUE_PATH = "data/review_queue.csv"

MATCHED_LOG_FIELDS = [
    "title", "rating", "tmdb_id", "matched_title", "year",
    "directors", "genres", "score", "timestamp",
]
REVIEW_QUEUE_FIELDS = [
    "title", "rating", "reason",
    "best_candidate_title", "best_candidate_year", "best_candidate_tmdb_id",
    "score", "timestamp",
]


def _now():
    return datetime.now(timezone.utc).isoformat()


def load_processed_titles(paths):
    processed = set()
    for path in paths:
        if not os.path.exists(path):
            continue
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                title = row.get("title")
                if title:
                    processed.add(matching.normalize_title(title))
    return processed


def read_csv_rows(path):
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_csv_row(path, fieldnames, row):
    file_exists = os.path.exists(path) and os.path.getsize(path) > 0
    with open(path, mode="a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def rewrite_csv(path, fieldnames, rows):
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def process_row(conn, title, rating, threshold, top_cast, dry_run):
    """Search + match + (optionally) enrich and load one movie.

    Returns ("matched", info) or ("review", info).
    """
    candidates = tmdb.search_candidates(title)
    best, score = matching.pick_best_candidate(title, candidates)

    if not best or score < threshold:
        reason = "No TMDB match found" if not best else "Low confidence match"
        return "review", {"reason": reason, "best": best, "score": score}

    details = tmdb.fetch_details(best["id"], top_cast=top_cast)
    if details is None:
        return "review", {"reason": "Details fetch failed", "best": best, "score": score}

    if not dry_run:
        db.load_enriched_movie(conn, details, rating)

    return "matched", {"details": details, "score": score}


def run_pipeline(args):
    conn = db.get_connection(args.db)

    if args.retry_review_queue:
        source_rows = read_csv_rows(REVIEW_QUEUE_PATH)
        rows = [{"title": r["title"], "rating": int(r["rating"]) if r.get("rating") else None} for r in source_rows]
        skip_titles = set()
    else:
        rows = ingest.get_cleaned_movies(args.input)
        skip_titles = set() if args.force else load_processed_titles([MATCHED_LOG_PATH, REVIEW_QUEUE_PATH])

    still_failed = []
    matched_count = 0
    queued_count = 0
    skipped_count = 0
    processed = 0

    for row in rows:
        title, rating = row["title"], row["rating"]

        if matching.normalize_title(title) in skip_titles:
            skipped_count += 1
            continue

        if args.limit is not None and processed >= args.limit:
            break
        processed += 1

        status, info = process_row(conn, title, rating, args.threshold, args.top_cast, args.dry_run)

        if status == "matched":
            details, score = info["details"], info["score"]
            director_names = ", ".join(d["name"] for d in details["directors"]) or "(none listed)"
            genre_names = ", ".join(g["name"] for g in details["genres"]) or "(none listed)"
            print(
                f"[SUCCESS] {title} -> {details['title']} ({details['release_year']}) "
                f"| dir: {director_names} | score={score:.2f}"
            )
            matched_count += 1
            if not args.dry_run:
                append_csv_row(MATCHED_LOG_PATH, MATCHED_LOG_FIELDS, {
                    "title": title,
                    "rating": rating,
                    "tmdb_id": details["tmdb_id"],
                    "matched_title": details["title"],
                    "year": details["release_year"],
                    "directors": director_names,
                    "genres": genre_names,
                    "score": f"{score:.3f}",
                    "timestamp": _now(),
                })
        else:
            best, score, reason = info["best"], info["score"], info["reason"]
            print(f" [REVIEW]  {title} -> {reason} (best guess: {best['title'] if best else 'none'}, score={score:.2f})")
            queued_count += 1
            still_failed.append({
                "title": title,
                "rating": rating,
                "reason": reason,
                "best_candidate_title": best.get("title") if best else "",
                "best_candidate_year": (best.get("release_date") or "")[:4] if best else "",
                "best_candidate_tmdb_id": best.get("id") if best else "",
                "score": f"{score:.3f}",
                "timestamp": _now(),
            })

    if not args.dry_run:
        if args.retry_review_queue:
            rewrite_csv(REVIEW_QUEUE_PATH, REVIEW_QUEUE_FIELDS, still_failed)
        else:
            for entry in still_failed:
                append_csv_row(REVIEW_QUEUE_PATH, REVIEW_QUEUE_FIELDS, entry)

    print(f"\n{matched_count} matched, {queued_count} queued for review, {skipped_count} skipped (already processed)")
    conn.close()


def build_parser():
    parser = argparse.ArgumentParser(description="Ingest, match, and enrich movies from CSV into SQLite.")
    parser.add_argument("--input", default=DEFAULT_INPUT, help="Path to the source CSV (default: %(default)s)")
    parser.add_argument("--db", default=None, help="Path to the SQLite database (default: config.DB_PATH)")
    parser.add_argument("--limit", type=int, default=None, help="Only process the first N unprocessed rows")
    parser.add_argument("--force", action="store_true", help="Ignore matched/review logs and reprocess everything")
    parser.add_argument("--retry-review-queue", action="store_true",
                         help="Re-run rows currently in data/review_queue.csv instead of --input")
    parser.add_argument("--threshold", type=float, default=matching.CONFIDENCE_THRESHOLD,
                         help="Minimum match confidence to auto-accept (default: %(default)s)")
    parser.add_argument("--top-cast", type=int, default=10, help="Number of top-billed cast members to store")
    parser.add_argument("--dry-run", action="store_true", help="Run matching/fetching but write nothing")
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    run_pipeline(args)
