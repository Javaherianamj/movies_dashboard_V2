import csv
from ingest import get_cleaned_movies
from tmdb import search_movie

def write_dead_letter_queue(failed_movies, filename="data/review_queue.csv"):
    if not failed_movies:
        return

    with open(filename, mode='w', encoding='utf-8', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(["title", "rating", "reason"])
        for movie in failed_movies:
            writer.writerow([movie["title"], movie["rating"], "Not found in TMDB"])
    print(f"\n[LOG] {len(failed_movies)} failed records written to {filename} for manual review.")

def run_pipeline():
    print("Starting Movie Enrichment Pipeline...\n")

    movies = get_cleaned_movies("data/sandbox.csv")

    successful_records = []
    failed_records = []

    print("Fetching metadata from TMDB...")
    for movie in movies:
        tmdb_metadata = search_movie(movie["title"])

        if tmdb_metadata:
            # Merge your personal rating with the TMDB data
            tmdb_metadata["user_rating"] = movie["rating"]
            successful_records.append(tmdb_metadata)
            # Assuming 'movie' is the dictionary from your CSV and 'tmdb_metadata' is the API response
            print(f"[SUCCESS] {movie['title']} -> {tmdb_metadata['title']} ({tmdb_metadata['release_year']}) | Score: {movie['rating']}")
        else:
            failed_records.append(movie)
            print(f" [FAILED]  Could not map: {movie['title']}")

    # Output the failures to the DLQ
    write_dead_letter_queue(failed_records)

    # Return the clean data to be used by the database script in the next step
    return successful_records

if __name__ == "__main__":
    final_data = run_pipeline()
    # Temporary print to prove we have the full data object
    if final_data:
        print("\nSample Data Ready for SQL:")
        print(final_data[0])
