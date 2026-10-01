"""python scripts/migrate_oauth.py : ajoute les index OAuth sans modifier les comptes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.database.mongo import get_database, close
from app.database.oauth_migration import ensure_oauth_indexes

if __name__ == "__main__":
    try:
        ensure_oauth_indexes(get_database())
        print("Index OAuth installés. Les comptes existants sont conservés.")
    finally:
        close()
