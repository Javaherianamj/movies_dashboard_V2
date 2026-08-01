import os

from src.ingest import get_cleaned_movies

FIXTURE_PATH = os.path.join(os.path.dirname(__file__), "fixtures", "sample_movies.csv")


def test_only_title_and_rating_keys_present():
    movies = get_cleaned_movies(FIXTURE_PATH)
    assert all(set(m.keys()) == {"title", "rating"} for m in movies)


def test_no_title_casing_applied():
    movies = get_cleaned_movies(FIXTURE_PATH)
    titles = [m["title"] for m in movies]
    assert "amelie" in titles
    assert "inception" in titles
    assert "Amelie" not in titles


def test_title_and_rating_stripped():
    movies = get_cleaned_movies(FIXTURE_PATH)
    pulp_fiction = next(m for m in movies if "pulp fiction" in m["title"])
    assert pulp_fiction["title"] == "pulp fiction"
    assert pulp_fiction["rating"] == 8


def test_blank_rating_becomes_none():
    movies = get_cleaned_movies(FIXTURE_PATH)
    portrait = next(m for m in movies if m["title"] == "portrait of a lady on fire")
    assert portrait["rating"] is None


def test_non_numeric_rating_becomes_none():
    movies = get_cleaned_movies(FIXTURE_PATH)
    notebook = next(m for m in movies if m["title"] == "the notebook")
    assert notebook["rating"] is None


def test_blank_title_row_skipped():
    movies = get_cleaned_movies(FIXTURE_PATH)
    titles = [m["title"] for m in movies]
    assert "" not in titles
    assert len(movies) == 5
