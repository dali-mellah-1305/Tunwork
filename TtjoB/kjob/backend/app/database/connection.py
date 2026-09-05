"""
SQLAlchemy database connection for the existing SQLite jobs.db.
Exposes `engine`, `SessionLocal`, and the `get_db` FastAPI dependency.
"""
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from typing import Generator

# ── Path resolution ───────────────────────────────────────────────────────────
# The scraper stores the DB at <repo_root>/data/jobs.db (relative to cwd when
# running from the project root).  We resolve the absolute path so the backend
# works regardless of the working directory it is launched from.
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# backend/ -> kjob/
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
_DB_PATH = os.path.join(_PROJECT_ROOT, "data", "jobs.db")

# Make sure the data directory exists (scraper may not have run yet).
os.makedirs(os.path.dirname(_DB_PATH), exist_ok=True)

DATABASE_URL = f"sqlite:///{_DB_PATH}"

# ── Engine & session factory ───────────────────────────────────────────────────
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # Required for SQLite + FastAPI
    echo=False,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


# ── FastAPI dependency ─────────────────────────────────────────────────────────
def get_db() -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session and guarantee it is closed afterwards."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
