from database import DatabaseManager

db = DatabaseManager("data/basket_analytics.db", "schema.sql")
db.initialise_database()

# Ask SQLite to list every table and view it just created
objects = db.fetch_all(
    "SELECT type, name FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY type, name;"
)
for obj in objects:
    print(obj)