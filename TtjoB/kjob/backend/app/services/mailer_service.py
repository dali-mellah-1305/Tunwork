import pandas as pd
from typing import List

# sys.path handling
import sys
import os
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from scraper.database import load_all_jobs_dict
from scraper.mailer import send_it_jobs_email, send_scrape_status_email, send_error_email
import scraper.mailer as mailer
from app.core.config import settings

class MailerService:
    def __init__(self):
        # Configure SMTP settings dynamically
        mailer.SMTP_HOST = settings.SMTP_HOST
        mailer.SMTP_PORT = settings.SMTP_PORT
        mailer.SMTP_USER = settings.SMTP_USER
        mailer.SMTP_PASSWORD = settings.SMTP_PASSWORD
        mailer.RECIPIENTS = settings.RECIPIENTS

    def send_it_jobs(self, max_jobs: int = 10) -> tuple[bool, str]:
        jobs = load_all_jobs_dict()
        if not jobs:
            return False, "Aucune offre d'emploi dans la base de données."
        df = pd.DataFrame(jobs)
        # Pass df and other arguments
        return send_it_jobs_email(
            df=df,
            total_new=len(jobs),
            total_dupes=0,
            sources_used="Base de données",
            max_jobs=max_jobs
        )

    def send_status(self, inserted: int, dups: int, sources_used: str, elapsed_time: int) -> tuple[bool, str]:
        return send_scrape_status_email(
            inserted=inserted,
            dups=dups,
            sources_used=sources_used,
            elapsed_time=elapsed_time
        )

mailer_service = MailerService()
