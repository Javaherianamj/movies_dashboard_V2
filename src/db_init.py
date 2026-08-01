import argparse

from src import db


def main():
    parser = argparse.ArgumentParser(description="Initialize the movies.db schema.")
    parser.add_argument("--db", default=None, help="Path to the SQLite database (default: config.DB_PATH)")
    parser.add_argument("--reset", action="store_true", help="Drop all tables before creating them")
    args = parser.parse_args()

    conn = db.get_connection(args.db)
    if args.reset:
        db.reset_schema(conn)
        print("Dropped existing tables.")

    db.init_schema(conn)
    print("Schema initialized.")


if __name__ == "__main__":
    main()
