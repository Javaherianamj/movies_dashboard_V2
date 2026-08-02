import time

import requests

from src import config

# Spoof a standard browser to prevent automatic bot-blocking
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "accept": "application/json",
}


def _auth_headers():
    if not config.TMDB_API_KEY:
        raise RuntimeError("TMDB_API_KEY not set — copy .env.example to .env")
    return {**HEADERS, "Authorization": f"Bearer {config.TMDB_API_KEY}"}


def search_candidates(title, max_results=5):
    """Return raw TMDB search result dicts for a title (no matching/scoring here)."""
    headers = _auth_headers()
    time.sleep(0.5)  # politeness: pause to prevent rate-limit bans

    search_url = "https://api.themoviedb.org/3/search/movie"
    search_params = {"query": title}

    try:
        response = requests.get(search_url, params=search_params, headers=headers, timeout=10)
        if response.status_code == 401:
            raise RuntimeError(
                "TMDB rejected the API key (401 Unauthorized) — "
                "check that TMDB_API_KEY in .env is your v4 Read Access Token."
            )
        if response.status_code != 200:
            return []
        return response.json().get("results", [])[:max_results]
    except requests.exceptions.RequestException:
        print(f"   [NETWORK ERROR] Search failed for '{title}'")
        return []


def fetch_details(tmdb_id, top_cast=10):
    """Fetch full movie details + credits for a TMDB id, or None on failure."""
    headers = _auth_headers()
    time.sleep(0.5)

    detail_url = f"https://api.themoviedb.org/3/movie/{tmdb_id}"
    detail_params = {"append_to_response": "credits"}

    try:
        response = requests.get(detail_url, params=detail_params, headers=headers, timeout=10)
        if response.status_code == 401:
            raise RuntimeError(
                "TMDB rejected the API key (401 Unauthorized) — "
                "check that TMDB_API_KEY in .env is your v4 Read Access Token."
            )
        if response.status_code != 200:
            return None

        full_data = response.json()
        release_date = full_data.get("release_date", "")
        credits = full_data.get("credits", {})

        crew = credits.get("crew", [])
        directors = [
            {"tmdb_person_id": member["id"], "name": member["name"]}
            for member in crew
            if member.get("job") == "Director"
        ]

        genres = [
            {"tmdb_genre_id": genre["id"], "name": genre["name"]}
            for genre in full_data.get("genres", [])
        ]

        cast_members = sorted(credits.get("cast", []), key=lambda c: c.get("order", 9999))[:top_cast]
        cast = [
            {"tmdb_person_id": member["id"], "name": member["name"], "role": member.get("character")}
            for member in cast_members
        ]

        return {
            "tmdb_id": full_data.get("id"),
            "title": full_data.get("title"),
            "release_year": int(release_date[:4]) if release_date else None,
            "runtime": full_data.get("runtime"),
            "genres": genres,
            "directors": directors,
            "cast": cast,
        }

    except requests.exceptions.RequestException:
        print(f"   [NETWORK ERROR] Details fetch failed for tmdb_id={tmdb_id}")
        return None
