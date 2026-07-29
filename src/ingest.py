import csv

def get_cleaned_movies(file_path):
    movies = []
    with open(file_path, mode='r', encoding='utf-8') as file:
        reader = csv.DictReader(file)
        
        for row in reader:
            clean_title = row['title'].strip().title()
            raw_rating = row['rating'].strip()
            clean_rating = int(raw_rating) if raw_rating.isdigit() else None
            
            # Add the cleaned data to our list
            movies.append({
                "title": clean_title, 
                "rating": clean_rating
            })
            
    return movies
