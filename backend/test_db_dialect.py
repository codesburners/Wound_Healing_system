
import sys
import os
import json

# Add backend to path
sys.path.append(os.getcwd())

with open("db_dialect_test.txt", "w") as f:
    try:
        from app.database import engine
        f.write(f"Dialect: {engine.dialect.name}\n")
        f.write(f"Driver: {engine.dialect.driver}\n")
        
        has_serializer = hasattr(engine.dialect, '_json_serializer')
        has_deserializer = hasattr(engine.dialect, '_json_deserializer')
        
        f.write(f"Has _json_serializer: {has_serializer}\n")
        f.write(f"Has _json_deserializer: {has_deserializer}\n")
        
        # Try finding public attributes
        has_public_serializer = hasattr(engine.dialect, 'json_serializer')
        f.write(f"Has json_serializer: {has_public_serializer}\n")

    except Exception as e:
        f.write(f"Error: {e}\n")
