"""Moteur SQLAlchemy et fabrique de sessions."""

from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,  # evite les connexions mortes apres inactivite
    future=True,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Dependance FastAPI : fournit une session et la referme systematiquement."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
