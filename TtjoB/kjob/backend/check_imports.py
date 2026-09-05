import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

print("1. Importing fastapi...", flush=True)
import fastapi

print("2. Importing sqlalchemy...", flush=True)
import sqlalchemy

print("3. Importing app.core.config...", flush=True)
from app.core.config import settings

print("4. Importing app.database.connection...", flush=True)
from app.database.connection import engine

print("5. Importing app.database.models...", flush=True)
from app.database.models import Job

print("6. Importing scraper.core...", flush=True)
from scraper.core import KeejobScraper

print("7. Importing scraper.tunisietravail_core...", flush=True)
from scraper.tunisietravail_core import TunisieTravailScraper

print("8. Importing scraper.database...", flush=True)
from scraper.database import save_jobs

print("9. Importing scraper.mailer...", flush=True)
from scraper.mailer import send_error_email

print("10. Importing app.services.scraper_service...", flush=True)
from app.services.scraper_service import scraper_service

print("11. Importing app.main...", flush=True)
from app.main import app

print("All imports successful!", flush=True)
