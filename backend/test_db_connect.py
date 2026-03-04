
import sys
import os

# Add backend to path so imports work
sys.path.append(os.getcwd())

with open("db_test_log.txt", "w") as f:
    f.write("Starting test...\n")
    print("Importing database module...")
    try:
        from app.database import engine, SessionLocal
        f.write("Database module imported.\n")
        
        f.write("Testing connection...\n")
        with engine.connect() as connection:
            f.write("Connection successful!\n")
    except Exception as e:
        f.write(f"Error: {e}\n")
        import traceback
        traceback.print_exc(file=f)
