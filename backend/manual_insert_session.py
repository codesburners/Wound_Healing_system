
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import WoundSession
from app.database import Base
import datetime
import os

# Create engine manually
DATABASE_URL = "oracle+oracledb://system:omsairam@localhost:1522/XE"
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_manual_session():
    db = SessionLocal()
    try:
        print("Creating session via SQLAlchemy...")
        new_session = WoundSession(session_name="SQLAlchemy Test Session")
        db.add(new_session)
        db.commit()
        db.refresh(new_session)
        print(f"Session created with ID: {new_session.id}")
    except Exception as e:
        print(f"Error creating session: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_manual_session()
