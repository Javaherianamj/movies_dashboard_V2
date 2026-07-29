import requests

API_KEY = "0bf1e17cbb0895b541a10922a73b6aed"

def search_movie(title):
    # Step 1: Search for the ID
    search_url = "https://api.themoviedb.org/3/search/movie"
    search_params = {"query": title, "api_key": API_KEY}

    search_response = requests.get(search_url, params=search_params)

    if search_response.status_code != 200:
        return None

    search_data = search_response.json().get("results", [])
    if not search_data:
        return None

    # Grab the ID of the top result
    tmdb_id = search_data[0].get("id")

    # Step 2: Fetch the complete dossier using the ID
    detail_url = f"https://api.themoviedb.org/3/movie/{tmdb_id}"
    # append_to_response=credits tells TMDB to include the cast/crew in the same request
    detail_params = {"api_key": API_KEY, "append_to_response": "credits"}

    detail_response = requests.get(detail_url, params=detail_params)

    if detail_response.status_code != 200:
        return None

    full_data = detail_response.json()

    # Extract everything we need for the database
    release_date = full_data.get("release_date", "")

    # Parse directors from the crew list
    crew = full_data.get("credits", {}).get("crew", [])
    directors = [member["name"] for member in crew if member["job"] == "Director"]

    # Parse genres
    genres = [genre["name"] for genre in full_data.get("genres", [])]

    return {
        "tmdb_id": full_data.get("id"),
        "title": full_data.get("title"),
        "release_year": release_date[:4] if release_date else None,
        "runtime": full_data.get("runtime"),
        "genres": genres,
        "directors": directors
    }
