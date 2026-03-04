"""
Database configuration and session management
"""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
from dotenv import load_dotenv

from pathlib import Path
env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

DATABASE_URL = os.getenv("DATABASE_URL", "oracle+oracledb://username:password@localhost:1521/xe")

engine = create_engine(DATABASE_URL)

# Patch Oracle dialect to support JSON
import json
if not hasattr(engine.dialect, "_json_serializer"):
    engine.dialect._json_serializer = json.dumps

if not hasattr(engine.dialect, "_json_deserializer"):
    def smart_json_loads(value):
        if isinstance(value, (dict, list)):
            return value
        if value is None:
            return None
        return json.loads(value)
    engine.dialect._json_deserializer = smart_json_loads
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    """
    Dependency for getting database session.
    Provides fallback handling for connection issues in AI pipeline contexts.
    """
    try:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Database connection offline: {e}. Pipeline running in stateless mode.")
        yield None

