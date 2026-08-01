import sqlite3

from src import config

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS movies (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    tmdb_id       INTEGER UNIQUE,
    title         TEXT NOT NULL,
    release_year  INTEGER,
    runtime       INTEGER,
    user_rating   INTEGER
);

CREATE TABLE IF NOT EXISTS genres (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    tmdb_genre_id  INTEGER UNIQUE,
    name           TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS people (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    tmdb_person_id  INTEGER UNIQUE,
    name            TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS movie_genres (
    movie_id  INTEGER NOT NULL REFERENCES movies(id) ON DELETE CASCADE,
    genre_id  INTEGER NOT NULL REFERENCES genres(id) ON DELETE CASCADE,
    PRIMARY KEY (movie_id, genre_id)
);

CREATE TABLE IF NOT EXISTS movie_directors (
    movie_id   INTEGER NOT NULL REFERENCES movies(id) ON DELETE CASCADE,
    person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    PRIMARY KEY (movie_id, person_id)
);

CREATE TABLE IF NOT EXISTS movie_cast (
    movie_id   INTEGER NOT NULL REFERENCES movies(id) ON DELETE CASCADE,
    person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    role       TEXT,
    PRIMARY KEY (movie_id, person_id)
);

CREATE INDEX IF NOT EXISTS idx_movie_genres_genre     ON movie_genres(genre_id);
CREATE INDEX IF NOT EXISTS idx_movie_directors_person ON movie_directors(person_id);
CREATE INDEX IF NOT EXISTS idx_movie_cast_person      ON movie_cast(person_id);
"""

# Children first, so DROP respects foreign keys.
TABLES_CHILD_FIRST = [
    "movie_cast",
    "movie_directors",
    "movie_genres",
    "movies",
    "genres",
    "people",
]


def get_connection(db_path=None):
    conn = sqlite3.connect(db_path or config.DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_schema(conn):
    conn.executescript(SCHEMA_SQL)
    conn.commit()


def reset_schema(conn):
    for table in TABLES_CHILD_FIRST:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.commit()


def get_or_create_genre(conn, tmdb_genre_id, name):
    cur = conn.execute("SELECT id FROM genres WHERE tmdb_genre_id = ?", (tmdb_genre_id,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur = conn.execute(
        "INSERT INTO genres (tmdb_genre_id, name) VALUES (?, ?)",
        (tmdb_genre_id, name),
    )
    return cur.lastrowid


def get_or_create_person(conn, tmdb_person_id, name):
    cur = conn.execute("SELECT id FROM people WHERE tmdb_person_id = ?", (tmdb_person_id,))
    row = cur.fetchone()
    if row:
        return row[0]
    cur = conn.execute(
        "INSERT INTO people (tmdb_person_id, name) VALUES (?, ?)",
        (tmdb_person_id, name),
    )
    return cur.lastrowid


def upsert_movie(conn, tmdb_id, title, release_year, runtime, user_rating):
    cur = conn.execute("SELECT id FROM movies WHERE tmdb_id = ?", (tmdb_id,))
    row = cur.fetchone()
    if row:
        movie_id = row[0]
        conn.execute(
            "UPDATE movies SET title = ?, release_year = ?, runtime = ?, user_rating = ? WHERE id = ?",
            (title, release_year, runtime, user_rating, movie_id),
        )
        return movie_id

    cur = conn.execute(
        "INSERT INTO movies (tmdb_id, title, release_year, runtime, user_rating) VALUES (?, ?, ?, ?, ?)",
        (tmdb_id, title, release_year, runtime, user_rating),
    )
    return cur.lastrowid


def link_genre(conn, movie_id, genre_id):
    conn.execute(
        "INSERT OR IGNORE INTO movie_genres (movie_id, genre_id) VALUES (?, ?)",
        (movie_id, genre_id),
    )


def link_director(conn, movie_id, person_id):
    conn.execute(
        "INSERT OR IGNORE INTO movie_directors (movie_id, person_id) VALUES (?, ?)",
        (movie_id, person_id),
    )


def link_cast(conn, movie_id, person_id, role):
    conn.execute(
        "INSERT OR IGNORE INTO movie_cast (movie_id, person_id, role) VALUES (?, ?, ?)",
        (movie_id, person_id, role),
    )


def load_enriched_movie(conn, enriched, user_rating):
    """Write one TMDB-enriched movie (+ genres/directors/cast) in a single transaction."""
    try:
        movie_id = upsert_movie(
            conn,
            tmdb_id=enriched["tmdb_id"],
            title=enriched["title"],
            release_year=enriched["release_year"],
            runtime=enriched["runtime"],
            user_rating=user_rating,
        )

        for genre in enriched.get("genres", []):
            genre_id = get_or_create_genre(conn, genre["tmdb_genre_id"], genre["name"])
            link_genre(conn, movie_id, genre_id)

        for director in enriched.get("directors", []):
            person_id = get_or_create_person(conn, director["tmdb_person_id"], director["name"])
            link_director(conn, movie_id, person_id)

        for cast_member in enriched.get("cast", []):
            person_id = get_or_create_person(conn, cast_member["tmdb_person_id"], cast_member["name"])
            link_cast(conn, movie_id, person_id, cast_member.get("role"))

        conn.commit()
        return movie_id
    except Exception:
        conn.rollback()
        raise
