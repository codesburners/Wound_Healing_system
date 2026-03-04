
import sys
try:
    import psycopg2
    print("psycopg2 imported successfully")
except ImportError as e:
    print(f"Error importing psycopg2: {e}")
    sys.exit(1)

from sqlalchemy import create_engine, text

# Use the URL from alembic.ini
DB_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/wound_healing_db"

print(f"Attempting to connect to {DB_URL}...")
try:
    engine = create_engine(DB_URL)
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        print("Database connection successful!")
        for row in result:
            print(f"Result: {row}")
except Exception as e:
    print(f"Connection failed: {e}")
    sys.exit(1)
