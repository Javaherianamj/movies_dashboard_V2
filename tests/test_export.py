import json
import math
import sqlite3

from src import db, export


def _make_conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")
    db.init_schema(conn)
    return conn


def _insert_movie(conn, tmdb_id, title, year, runtime, rating, genres=(), directors=(), cast=()):
    enriched = {
        "tmdb_id": tmdb_id,
        "title": title,
        "release_year": year,
        "runtime": runtime,
        "genres": [{"tmdb_genre_id": 100 + i, "name": g} for i, g in enumerate(genres)],
        "directors": [{"tmdb_person_id": 1000 + i, "name": d} for i, d in enumerate(directors)],
        "cast": [{"tmdb_person_id": 2000 + i, "name": c, "role": "Someone"} for i, c in enumerate(cast)],
    }
    db.load_enriched_movie(conn, enriched, rating)


def test_zero_runtime_becomes_null():
    conn = _make_conn()
    _insert_movie(conn, 1, "Placeholder Movie", None, 0, 5)
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    movie = payload["movies"][0]
    assert movie["runtime"] is None
    assert "no_runtime" in movie["flags"]


def test_totals_count_unrated_correctly():
    conn = _make_conn()
    _insert_movie(conn, 1, "Rated", 2000, 100, 7)
    _insert_movie(conn, 2, "Unrated", 2001, 90, None)
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    assert payload["totals"]["movies"] == 2
    assert payload["totals"]["rated"] == 1
    assert payload["totals"]["unrated"] == 1


def test_missing_metadata_flags():
    conn = _make_conn()
    _insert_movie(conn, 1, "Bare Movie", None, None, None, genres=[], directors=[], cast=[])
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    flags = payload["movies"][0]["flags"]
    assert set(flags) == {"no_year", "no_runtime", "no_rating", "no_genre", "no_director", "no_cast"}


def test_out_of_range_rating_flagged_not_dropped():
    conn = _make_conn()
    _insert_movie(conn, 1, "Loved It", 2020, 120, 12)
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    movie = payload["movies"][0]
    assert movie["rating"] == 12
    assert "rating_out_of_range" in movie["flags"]


def test_json_serializable_and_no_nan():
    conn = _make_conn()
    _insert_movie(conn, 1, "Full Movie", 2010, 100, 8, genres=["Drama"], directors=["A Director"], cast=["An Actor"])
    _insert_movie(conn, 2, "Empty Movie", None, None, None)
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    text = json.dumps(payload)
    assert "NaN" not in text
    reloaded = json.loads(text)
    assert len(reloaded["movies"]) == 2


def test_missing_matched_log_degrades_gracefully(capsys):
    conn = _make_conn()
    _insert_movie(conn, 1, "Some Movie", 2010, 100, 8)
    payload = export.build_payload(conn, matched_log_path="/nonexistent/path.csv")
    movie = payload["movies"][0]
    assert movie["source_title"] is None
    assert movie["match_score"] is None
    assert "dupes" not in movie
    captured = capsys.readouterr()
    assert "warning" in captured.out


def test_duplicate_matched_log_rows_become_dupes(tmp_path):
    conn = _make_conn()
    _insert_movie(conn, 42, "The Real Title", 2010, 100, 8)

    log_path = tmp_path / "matched_log.csv"
    log_path.write_text(
        "title,rating,tmdb_id,matched_title,year,directors,genres,score,timestamp\n"
        "the real title,8,42,The Real Title,2010,,,1.000,2026-01-01T00:00:00+00:00\n"
        "alt spelling,7,42,The Real Title,2010,,,0.900,2026-01-01T00:00:01+00:00\n"
    )
    payload = export.build_payload(conn, matched_log_path=str(log_path))
    movie = payload["movies"][0]
    assert movie["source_title"] == "the real title"
    assert movie["dupes"] == [{"source_title": "alt spelling", "rating": 7}]
    assert "duplicate_entry" in movie["flags"]


def test_build_dashboard_html_embeds_data(tmp_path):
    template = tmp_path / "template.html"
    template.write_text("<html>/*__MOVIE_DATA__*/</html>")
    output = tmp_path / "out.html"
    payload = {"totals": {"movies": 1}, "movies": [{"title": "A </script> Movie"}]}
    export.build_dashboard_html(payload, template_path=str(template), output_path=str(output))
    html = output.read_text()
    assert "<\\/script>" in html
    assert "/*__MOVIE_DATA__*/" not in html
