"""Run from backend: python -m scripts.migrate_billing"""

from app.database.mongo import get_database, close
from app.database.billing_migration import migrate

if __name__ == "__main__":
    try:
        migrate(get_database())
        print("Billing indexes and draft catalog ready; existing documents preserved.")
    finally:
        close()
