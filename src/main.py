from ingest import get_cleaned_movies
from tmdb import search_movie

def run_pipeline():
    print("🚀 Starting Movie Enrichment Pipeline...\n")
    
    # 1. Extract and Clean
    print("📂 Reading sandbox.csv...")
    movies = get_cleaned_movies("data/sandbox.csv")
    
    # 2. Enrich
    print("\n🌐 Fetching metadata from TMDB...")
    for movie in movies:
        # Pass the cleaned title to our TMDB script
        tmdb_metadata = search_movie(movie["title"])
        
        if tmdb_metadata:
            print(f"   [SUCCESS] '{movie['title']}' mapped to '{tmdb_metadata['tmdb_title']}' ({tmdb_metadata['release_year']})")
        else:
            print(f"   [FAILED] Could not find metadata for '{movie['title']}'")
            
if __name__ == "__main__":
    run_pipeline()
