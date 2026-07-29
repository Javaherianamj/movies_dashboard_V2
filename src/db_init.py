import sqlite3

# 1. Establish a connection
# If 'movies.db' does not exist in the data folder, SQLite creates it automatically.
connection = sqlite3.connect("data/movies.db")

# 2. Create a cursor
# The cursor is the object that actually executes SQL commands in the database.
cursor = connection.cursor()

# 3. Define the Schema (The blueprint)
# We are creating a simple table with three columns: id, title, and year.
cursor.execute("""
    CREATE TABLE IF NOT EXISTS movies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        year INTEGER
    )
""")

# 4. Insert the Vertical Slice
# We inject a single hardcoded movie to prove the system works.
cursor.execute("""
    INSERT INTO movies (title, year) 
    VALUES ('Portrait Of A Lady On Fire ', 2019)
""")

# 5. Commit and Close
# Changes are not saved to the file until you explicitly commit them.
connection.commit()
connection.close()

print("Database initialized and vertical slice inserted successfully.")
