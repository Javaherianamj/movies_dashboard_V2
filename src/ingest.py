import csv

TITLE_COLUMN = " movie"
RATING_COLUMN = "grade"


def get_cleaned_movies(file_path):
    """Read a movies CSV, keeping only the title and rating columns.

    Real source files (my_movies.csv) have many extra columns (genre flags,
    watch count, etc.) that are ignored here — TMDB is the source of truth
    for everything except title and user rating.
    """
    movies = []
    with open(file_path, mode="r", encoding="utf-8") as file:
        reader = csv.DictReader(file)

        for row in reader:
            raw_title = (row.get(TITLE_COLUMN) or "").strip()
            if not raw_title:
                continue

            raw_rating = (row.get(RATING_COLUMN) or "").strip()
            try:
                clean_rating = float(raw_rating)
                if clean_rating.is_integer():
                    clean_rating = int(clean_rating)
            except ValueError:
                clean_rating = None

            movies.append({
                "title": raw_title,
                "rating": clean_rating,
            })

    return movies
