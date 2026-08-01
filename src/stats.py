import argparse
import statistics as stats_lib

from src import db


def print_header(title):
    print(f"\n=== {title} ===")


def print_bar_chart(rows, label_key, value_key, width=40):
    if not rows:
        print("(no data)")
        return
    max_value = max(row[value_key] for row in rows) or 1
    for row in rows:
        bar_len = int((row[value_key] / max_value) * width)
        print(f"{str(row[label_key]):>6} | {'#' * bar_len} {row[value_key]}")


def overview(conn):
    print_header("OVERVIEW")
    total = conn.execute("SELECT COUNT(*) FROM movies").fetchone()[0]
    if total == 0:
        print("No movies in database.")
        return

    min_year, max_year = conn.execute(
        "SELECT MIN(release_year), MAX(release_year) FROM movies WHERE release_year IS NOT NULL"
    ).fetchone()
    ratings = [r[0] for r in conn.execute(
        "SELECT user_rating FROM movies WHERE user_rating IS NOT NULL"
    ).fetchall()]

    print(f"Total movies: {total}")
    if min_year is not None:
        print(f"Year range: {min_year}-{max_year}")
    if ratings:
        print(f"Average rating: {stats_lib.mean(ratings):.2f}")
        print(f"Median rating: {stats_lib.median(ratings):.2f}")


def rating_distribution(conn):
    print_header("RATING DISTRIBUTION")
    rows = conn.execute(
        "SELECT user_rating AS rating, COUNT(*) AS count FROM movies "
        "WHERE user_rating IS NOT NULL GROUP BY user_rating ORDER BY user_rating"
    ).fetchall()
    print_bar_chart([{"rating": r[0], "count": r[1]} for r in rows], "rating", "count")


def _grouped_avg_ratings(conn, query, min_count):
    """Run a (name, user_rating) query and aggregate into avg/count per name,
    sorted by average rating descending. SQLite has no built-in MEDIAN/stats
    aggregate, so grouping is done in Python."""
    grouped = {}
    for name, rating in conn.execute(query).fetchall():
        grouped.setdefault(name, []).append(rating)

    result = [
        (name, stats_lib.mean(ratings), len(ratings))
        for name, ratings in grouped.items()
        if len(ratings) >= min_count
    ]
    result.sort(key=lambda r: r[1], reverse=True)
    return result


def _print_grouped(result, limit=None):
    rows = result[:limit] if limit else result
    if not rows:
        print("(no data)")
        return
    for name, avg_rating, count in rows:
        print(f"{name:<25} avg={avg_rating:.2f}  count={count}")


def by_genre(conn, min_count):
    print_header("BY GENRE")
    result = _grouped_avg_ratings(
        conn,
        """
        SELECT g.name, m.user_rating
        FROM movies m
        JOIN movie_genres mg ON mg.movie_id = m.id
        JOIN genres g ON g.id = mg.genre_id
        WHERE m.user_rating IS NOT NULL
        """,
        min_count,
    )
    _print_grouped(result)


def by_director(conn, min_count):
    print_header("BY DIRECTOR")
    result = _grouped_avg_ratings(
        conn,
        """
        SELECT p.name, m.user_rating
        FROM movies m
        JOIN movie_directors md ON md.movie_id = m.id
        JOIN people p ON p.id = md.person_id
        WHERE m.user_rating IS NOT NULL
        """,
        min_count,
    )
    _print_grouped(result)


def top_actors(conn, min_count):
    print_header("TOP ACTORS")
    result = _grouped_avg_ratings(
        conn,
        """
        SELECT p.name, m.user_rating
        FROM movies m
        JOIN movie_cast mc ON mc.movie_id = m.id
        JOIN people p ON p.id = mc.person_id
        WHERE m.user_rating IS NOT NULL
        """,
        min_count,
    )
    _print_grouped(result, limit=15)


def by_decade(conn):
    print_header("BY DECADE")
    rows = conn.execute(
        "SELECT release_year, user_rating FROM movies "
        "WHERE release_year IS NOT NULL AND user_rating IS NOT NULL"
    ).fetchall()
    grouped = {}
    for year, rating in rows:
        decade = (year // 10) * 10
        grouped.setdefault(decade, []).append(rating)

    if not grouped:
        print("(no data)")
        return
    for decade in sorted(grouped):
        ratings = grouped[decade]
        print(f"{decade}s   avg={stats_lib.mean(ratings):.2f}  count={len(ratings)}")


def top_and_bottom_rated(conn):
    print_header("TOP 10 RATED MOVIES")
    rows = conn.execute(
        "SELECT title, release_year, user_rating FROM movies "
        "WHERE user_rating IS NOT NULL ORDER BY user_rating DESC, title LIMIT 10"
    ).fetchall()
    for title, year, rating in rows:
        print(f"{rating:>4}  {title} ({year})")

    print_header("BOTTOM 10 RATED MOVIES")
    rows = conn.execute(
        "SELECT title, release_year, user_rating FROM movies "
        "WHERE user_rating IS NOT NULL ORDER BY user_rating ASC, title LIMIT 10"
    ).fetchall()
    for title, year, rating in rows:
        print(f"{rating:>4}  {title} ({year})")


def _pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mean_x, mean_y = stats_lib.mean(xs), stats_lib.mean(ys)
    cov = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    std_x = (sum((x - mean_x) ** 2 for x in xs)) ** 0.5
    std_y = (sum((y - mean_y) ** 2 for y in ys)) ** 0.5
    if std_x == 0 or std_y == 0:
        return None
    return cov / (std_x * std_y)


def runtime_vs_rating(conn):
    print_header("RUNTIME vs RATING")
    rows = conn.execute(
        "SELECT runtime, user_rating FROM movies WHERE runtime IS NOT NULL AND user_rating IS NOT NULL"
    ).fetchall()
    if len(rows) < 2:
        print("(not enough data)")
        return
    runtimes = [r[0] for r in rows]
    ratings = [r[1] for r in rows]
    correlation = _pearson(runtimes, ratings)
    if correlation is None:
        print("(not enough variance to compute correlation)")
    else:
        print(f"Pearson correlation coefficient: {correlation:.3f}  (n={len(rows)})")


def run_report(db_path, min_count):
    conn = db.get_connection(db_path)
    overview(conn)
    rating_distribution(conn)
    by_genre(conn, min_count)
    by_director(conn, min_count)
    by_decade(conn)
    top_actors(conn, min_count)
    top_and_bottom_rated(conn)
    runtime_vs_rating(conn)
    conn.close()


def build_parser():
    parser = argparse.ArgumentParser(description="Print a statistics report for the movies database.")
    parser.add_argument("--db", default=None, help="Path to the SQLite database (default: config.DB_PATH)")
    parser.add_argument("--min-count", type=int, default=3, help="Minimum movies to include a genre/director/actor group")
    return parser


if __name__ == "__main__":
    args = build_parser().parse_args()
    run_report(args.db, args.min_count)
