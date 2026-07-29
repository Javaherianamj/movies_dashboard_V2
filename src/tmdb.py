import requests
import time

API_KEY = "0bf1e17cbb0895b541a10922a73b6aed"
# Spoof a standard browser to prevent automatic bot-blocking
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

def search_movie(title):
    # Politeness: Pause for 0.5 seconds to prevent rate-limit bans
    time.sleep(0.5)

    search_url = "https://api.themoviedb.org/3/search/movie"
    search_params = {"query": title, "api_key": API_KEY}

    # The Try block attempts the dangerous network operations
    try:
        # timeout=10 ensures the script gives up if the server hangs indefinitely
        search_response = requests.get(search_url, params=search_params, headers=HEADERS, timeout=10)

        if search_response.status_code != 200:
            return None

        search_data = search_response.json().get("results", [])
        if not search_data:
            return None

        tmdb_id = search_data[0].get("id")

        detail_url = f"https://api.themoviedb.org/3/movie/{tmdb_id}"
        detail_params = {"api_key": API_KEY, "append_to_response": "credits"}

        detail_response = requests.get(detail_url, params=detail_params, headers=HEADERS, timeout=10)

        if detail_response.status_code != 200:
            return None

        full_data = detail_response.json()
        release_date = full_data.get("release_date", "")

        crew = full_data.get("credits", {}).get("crew", [])
        directors = [member["name"] for member in crew if member["job"] == "Director"]
        genres = [genre["name"] for genre in full_data.get("genres", [])]

        return {
            "tmdb_id": full_data.get("id"),
            "title": full_data.get("title"),
            "release_year": release_date[:4] if release_date else None,
            "runtime": full_data.get("runtime"),
            "genres": genres,
            "directors": directors
        }

    # The Except block catches the error instead of crashing the program
    except requests.exceptions.RequestException as e:
        # Print a short error so we know it failed, but let the script continue
        print(f"   [NETWORK ERROR] Connection failed for '{title}'")
        return None
