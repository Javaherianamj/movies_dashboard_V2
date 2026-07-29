import csv

def clean_movie_data(file_path):
    # 'with open' ensures the file is safely closed even if the script crashes
    with open(file_path, mode='r', encoding='utf-8') as file:
        # DictReader automatically uses the first row (title, rating) as column names
        reader = csv.DictReader(file)
        
        for row in reader:
            # 1. Clean the Title: strip() removes leading/trailing spaces
            # title() capitalizes the first letter of each word (e.g., 'pulp fiction' -> 'Pulp Fiction')
            raw_title = row['title']
            clean_title = raw_title.strip().title()
            
            # 2. Clean the Rating: Handle missing or bad numbers safely
            raw_rating = row['rating'].strip()
            if raw_rating.isdigit():
                clean_rating = int(raw_rating)
            else:
                clean_rating = None # Represents a missing score (NULL in SQL)
            
            # 3. Output the cleaned data to the terminal
            print(f"Ready for API -> Title: '{clean_title}' | Rating: {clean_rating}")

if __name__ == "__main__":
    clean_movie_data("data/sandbox.csv")
