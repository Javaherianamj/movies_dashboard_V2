import os

from dotenv import load_dotenv

load_dotenv()

TMDB_API_KEY = os.environ.get("TMDB_API_KEY")
DB_PATH = os.environ.get("MOVIES_DB_PATH", "data/movies.db")
