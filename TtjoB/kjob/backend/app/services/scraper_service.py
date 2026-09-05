import threading
import time
from typing import List, Optional
import pandas as pd
from datetime import datetime

# sys.path handling
import sys
import os
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_PROJECT_ROOT = os.path.dirname(_BACKEND_DIR)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from scraper.core import KeejobScraper
from scraper.tunisietravail_core import TunisieTravailScraper
from scraper.database import save_jobs
from scraper.mailer import send_it_jobs_email, send_scrape_status_email, send_error_email
import scraper.mailer as mailer
from app.core.config import settings

class ScraperService:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super(ScraperService, cls).__new__(cls)
                    cls._instance._init_service()
        return cls._instance

    def _init_service(self):
        self.status = "idle"  # idle, running, completed, failed, stopped
        self.logs: List[str] = []
        self.inserted = 0
        self.dups = 0
        self.sources_used = ""
        self._thread: Optional[threading.Thread] = None
        self._scrapers = []
        self.lock = threading.Lock()

    @property
    def is_running(self) -> bool:
        with self.lock:
            return self.status == "running"

    def start(self, config):
        with self.lock:
            if self.status == "running":
                raise ValueError("Scraping is already running")
            self.status = "running"
            self.logs = []
            self.inserted = 0
            self.dups = 0
            self.sources_used = config.source
            self._scrapers = []
            
            # Configure SMTP settings dynamically
            mailer.SMTP_HOST = settings.SMTP_HOST
            mailer.SMTP_PORT = settings.SMTP_PORT
            mailer.SMTP_USER = settings.SMTP_USER
            mailer.SMTP_PASSWORD = settings.SMTP_PASSWORD
            mailer.RECIPIENTS = settings.RECIPIENTS

            self._thread = threading.Thread(target=self._run_scraping, args=(config,))
            self._thread.daemon = True
            self._thread.start()

    def stop(self):
        with self.lock:
            if self.status != "running":
                return
            self.add_log("Demande d'arrêt reçue, arrêt en cours...")
            for scraper in self._scrapers:
                try:
                    scraper.stop()
                except Exception as e:
                    self.add_log(f"Erreur lors de l'arrêt du scraper: {e}")
            self.status = "stopped"

    def get_logs(self) -> List[str]:
        with self.lock:
            return list(self.logs)

    def add_log(self, message: str):
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        formatted = f"[{now_str}] {message}"
        with self.lock:
            self.logs.append(formatted)

    def get_status(self) -> dict:
        with self.lock:
            return {
                "status": self.status,
                "logs": list(self.logs),
                "inserted": self.inserted,
                "dups": self.dups,
                "sources_used": self.sources_used
            }

    def _run_scraping(self, config):
        start_time = time.time()
        self.add_log(f"Début du scraping pour les sources: {config.source}")
        self.add_log(f"Configuration: date_filter={config.date_filter}, pages={config.pages}, mode={config.mode}, delay={config.delay}")

        all_scraped_jobs = []
        
        sources_to_run = []
        if config.source in ("Keejob", "Les deux"):
            sources_to_run.append("Keejob")
        if config.source in ("TunisieTravail", "Les deux"):
            sources_to_run.append("TunisieTravail")

        detail_mode = (config.mode == 'Complet (Détails)')

        for source in sources_to_run:
            # Check if stopped dynamically
            with self.lock:
                if self.status == "stopped":
                    break

            self.add_log(f"Démarrage du scraper pour {source}...")
            
            try:
                if source == "Keejob":
                    scraper = KeejobScraper(delay=config.delay)
                else:
                    scraper = TunisieTravailScraper(delay=config.delay)

                with self.lock:
                    self._scrapers.append(scraper)

                def progress_callback(progress_fraction, max_steps, message):
                    percent = int(progress_fraction * 100)
                    self.add_log(f"[{source}] {message} ({percent}%)")

                jobs = scraper.scrape(
                    pages=config.pages,
                    date_filter=config.date_filter,
                    detail_mode=detail_mode,
                    on_progress=progress_callback
                )
                
                self.add_log(f"Scraper {source} terminé avec {len(jobs)} offres trouvées.")
                all_scraped_jobs.extend(jobs)
            except Exception as e:
                self.add_log(f"Erreur avec le scraper {source}: {e}")
                import traceback
                self.add_log(traceback.format_exc())

        # Check stopped state
        with self.lock:
            if self.status == "stopped":
                self.add_log("Scraping arrêté par l'utilisateur. Enregistrement des données partielles...")
            
        elapsed = int(time.time() - start_time)

        if all_scraped_jobs:
            self.add_log(f"Enregistrement de {len(all_scraped_jobs)} offres dans la base de données...")
            try:
                ins, dup, dup_logs = save_jobs(all_scraped_jobs)
                with self.lock:
                    self.inserted = ins
                    self.dups = dup
                self.add_log(f"Enregistrement terminé: {ins} insérés, {dup} doublons ignorés.")
                for d_log in dup_logs:
                    self.add_log(d_log)
                
                # Send email notifications
                df = pd.DataFrame(all_scraped_jobs)
                
                self.add_log("Envoi des e-mails en cours...")
                # 1. Send IT jobs email
                try:
                    success, msg = send_it_jobs_email(
                        df=df,
                        total_new=ins,
                        total_dupes=dup,
                        sources_used=config.source,
                        max_jobs=10
                    )
                    self.add_log(f"Email d'alertes IT: {msg}")
                except Exception as mail_err:
                    self.add_log(f"Erreur d'envoi d'email IT: {mail_err}")
                
                # 2. Send Status email
                try:
                    success, msg = send_scrape_status_email(
                        inserted=ins,
                        dups=dup,
                        sources_used=config.source,
                        elapsed_time=elapsed
                    )
                    self.add_log(f"Email de statut global: {msg}")
                except Exception as mail_err:
                    self.add_log(f"Erreur d'envoi d'email statut: {mail_err}")

            except Exception as db_err:
                self.add_log(f"Erreur d'enregistrement dans la base de données: {db_err}")
                try:
                    send_error_email("Erreur Base de Données", str(db_err), sources_attempted=config.source)
                except Exception as err:
                    self.add_log(f"Erreur d'envoi d'email d'erreur: {err}")
        else:
            self.add_log("Aucune offre n'a été récupérée. Aucun e-mail d'alerte IT n'a été envoyé.")
            # Still send status email
            try:
                success, msg = send_scrape_status_email(
                    inserted=0,
                    dups=0,
                    sources_used=config.source,
                    elapsed_time=elapsed
                )
                self.add_log(f"Email de statut global: {msg}")
            except Exception as mail_err:
                self.add_log(f"Erreur d'envoi d'email statut: {mail_err}")

        with self.lock:
            if self.status != "stopped":
                self.status = "completed"
            self.add_log(f"Scraping terminé en {elapsed} secondes. Statut final: {self.status}")

scraper_service = ScraperService()
