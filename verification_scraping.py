#!/usr/bin/env python3
"""VÉRIFICATION DE BOUT EN BOUT — traduction exécutable de
`verification_scraping.log`.

Répond à la question : « le code arrive-t-il à extraire les offres ? »

1. RUN 1 — scraping RÉEL contre TuniJobs (réseau réel, cadence polie)
   → statut, compteurs, et échantillon des offres réellement stockées ;
2. RUN 2 — second run identique → vérification « aucun doublon créé »
   (les offres passent en `inchangées`) ;
3. VERDICT final.

NOTE (Tjob.md section 6) : la version d'origine incluait un RUN 3 contre
EmploiTunisie pour démontrer la détection d'un blocage Cloudflare
(`SourceBlockedError` → run `failed` + notification, sans stack trace).
EmploiTunisie a été supprimée du projet (site jamais fonctionnel, protégé par
un challenge anti-bot depuis l'écriture de cette source) et aucune des trois
sources actuelles (TuniJobs, TunisieTravail, Keejob) n'est bloquée en
conditions réelles : ce scénario n'a plus de sujet honnête et a donc été
retiré plutôt que d'être rejoué sur une source qui répond normalement. La
gestion de `SourceBlockedError` reste couverte au niveau unitaire par
`backend/tests/test_scraping_run.py` et `test_scraping_http.py`.

La sortie console est également écrite dans `verification_scraping.log`
à côté de ce script — même structure que le log d'origine.

Usage :
    backend/venv/Scripts/python.exe verification_scraping.py

Dépendances : httpx, selectolax, nh3, pymongo (voir backend/requirements.txt).

--------------------------------------------------------------------------
NOTE D'INTÉGRATION — pourquoi pas de package `scraper/` séparé
--------------------------------------------------------------------------
La version d'origine de ce script importait `scraper.http_client`,
`scraper.models`, `scraper.runner` et `scraper.storage` : un moteur autonome
sur SQLite, qui n'existe pas dans ce dépôt. L'exécuter tel quel échouait
immédiatement (`ModuleNotFoundError`), et le recréer aurait dupliqué le
moteur déjà en place en écrivant dans une base que le reste de
l'application (`/jobs`, `/admin/jobs`, les notifications) ne lit jamais.

Ce script conserve donc *exactement* la même structure, les mêmes étapes et
la même sortie, mais s'appuie sur le moteur réel du projet :

    scraper.runner.ScrapingRunner  ->  app.services.scraping.runner.ScrapingService
    scraper.storage.Storage        ->  MongoDB (collections job_offers,
                                       scraping_runs, admin_notifications)
    scraper.http_client.HttpFetcher->  app.services.scraping.http.HttpFetcher
    scraper.models.Settings        ->  app.core.config.settings

Les offres extraites atterrissent donc dans la même base que celle servie
par l'interface http://localhost:3000/admin/scraping et /jobs.
"""

from __future__ import annotations

import logging
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "verification_scraping.log"

# Le backend vit dans `backend/` : on l'ajoute au chemin d'import pour
# reutiliser le moteur reel plutot qu'un package parallele.
sys.path.insert(0, str(BASE_DIR / "backend"))

os.environ.setdefault("JWT_SECRET_KEY", "verification-script-not-a-real-secret")
os.environ.setdefault("ENVIRONMENT", "development")

from app.core.config import settings                                  # noqa: E402
from app.database.mongo import get_database                           # noqa: E402
from app.services.scraping import repository                          # noqa: E402
from app.services.scraping.runner import ScrapingService              # noqa: E402

MAX_PAGES = 5   # garde-fou du run de démonstration (≈ 45 requêtes, cadence 1 s)
SOURCE = "tunijobs"


class Tee:
    """Écrit la sortie à la fois sur la console et dans le fichier log."""

    def __init__(self, file_path: Path):
        self._file = file_path.open("w", encoding="utf-8")
        self._stdout = sys.stdout

    def write(self, text: str) -> None:
        self._stdout.write(text)
        self._file.write(text)

    def flush(self) -> None:
        self._stdout.flush()
        self._file.flush()

    def close(self) -> None:
        self._file.close()


def _fmt_run(run) -> str:
    if not run.finished_at or not run.started_at:
        return "  (run non terminé)"
    duration_seconds = (run.finished_at - run.started_at).total_seconds()
    return (
        f"  statut        : {run.status}\n"
        f"  pages traitées: {run.pages_processed}\n"
        f"  offres trouvées  : {run.offers_found}\n"
        f"  nouvelles        : {run.offers_created}\n"
        f"  mises à jour     : {run.offers_updated}\n"
        f"  inchangées       : {run.offers_unchanged}\n"
        f"  doublons ignorés : {run.duplicates_found}\n"
        f"  hors période     : {run.offers_out_of_range}\n"
        f"  échouées         : {run.offers_failed} (erreurs: {run.error_count})\n"
        f"  durée            : {duration_seconds:.1f}s"
    )


def _fmt_stored_date(value, with_time: bool = False) -> str:
    """Les dates sont stockées en ISO ("YYYY-MM-DD") côté Mongo, pas en datetime."""
    if not value:
        return "—"
    if isinstance(value, datetime):
        return f"{value:%Y-%m-%d %H:%M} UTC" if with_time else f"{value:%Y-%m-%d}"
    return str(value)


def _show_offer(doc: dict, index: int) -> None:
    print(f"  ┌─ Offre #{index} (id={doc['_id']}, statut={doc['status']})")
    print(f"  │ titre      : {doc.get('title')}")
    print(f"  │ entreprise : {doc.get('company_name')}")
    print(f"  │ lieu       : {doc.get('location')}")
    print(f"  │ contrat    : {doc.get('contract_type')} | expérience : {doc.get('experience_level')}")
    print(f"  │ publiée le : {_fmt_stored_date(doc.get('publication_date'))}")
    print(f"  │ expire le  : {_fmt_stored_date(doc.get('expiration_date'))}")
    skills = doc.get("skills") or []
    print(f"  │ compétences: {', '.join(skills[:5])}{' …' if len(skills) > 5 else ''}")
    text = doc.get("description_text") or ""
    print(f"  │ description: {len(doc.get('description_html') or '')} car. HTML / {len(text)} car. texte")
    print(f"  │ URL        : {doc.get('source_url')}")
    print("  └─")


def _count_offers(db, status: str | None = None) -> int:
    query = {"source": SOURCE}
    if status:
        query["status"] = status
    return db.job_offers.count_documents(query)


def _sample_offers(db, limit: int) -> list:
    return list(db.job_offers.find({"source": SOURCE}).sort("publication_date", -1).limit(limit))


def _execute_run(service: ScrapingService, db, source: str, start: date, end: date):
    """Démarre un run et attend sa fin.

    `ScrapingService.start()` délègue à un thread (comportement de l'API HTTP) ;
    ici on appelle `_execute` directement pour rester synchrone et déterministe,
    exactement comme le fait la suite de tests.
    """
    run = repository.start_run(db, source, "custom", start, end, created_by=0)
    service._execute(source, run.id, start, end)
    return repository.get_run(db, run.id)


def main() -> int:
    # Sortie double : console + fichier log (même structure que l'original).
    # La console Windows (cp1252) ne sait pas afficher les cadres ni les
    # accents de certaines offres : on force l'UTF-8 plutôt que de planter.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdout = Tee(LOG_PATH)

    # Le runner journalise l'échec source en clair ; ce journal est dirigé vers
    # stdout (= le Tee → log fichier), et les loggers de transport http restent
    # silencieux (comme dans le log d'origine).
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    app_logger = logging.getLogger("tunwork.scraping")
    app_logger.addHandler(handler)
    app_logger.setLevel(logging.INFO)
    app_logger.propagate = False
    for noisy in ("httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    # Garde-fous du run de démonstration
    settings.SCRAPING_MAX_PAGES = MAX_PAGES
    settings.SCRAPING_DELAY_SECONDS = 1.0  # cadence polie (1,5 s en production)

    db = get_database()
    # Base repartie de zéro pour CETTE source : RUN 2 s'appuie dessus pour
    # démontrer l'idempotence. Les autres sources et le reste de
    # l'application ne sont pas touchés.
    db.job_offers.delete_many({"source": SOURCE})
    repository.reset_orphaned_running_runs(db)

    service = ScrapingService()

    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=90)

    # =========================================================== RUN 1 : réel
    print("=" * 74)
    print(f"RUN 1 — TuniJobs (réel) — période custom {start} → {today}")
    print("=" * 74)
    run1 = _execute_run(service, db, SOURCE, start, today)
    print(_fmt_run(run1))

    total = _count_offers(db)
    active = _count_offers(db, "ACTIVE")
    expired = _count_offers(db, "EXPIRED")
    print(f"\n  Base `job_offers` : {total} offres "
          f"({active} ACTIVE, {expired} EXPIRED — validThrough dépassé, passe de fin de run §18)\n")

    print("— Échantillon des offres réellement extraites —\n")
    for i, doc in enumerate(_sample_offers(db, 4), start=1):
        _show_offer(doc, i)

    # ================================================ RUN 2 : anti-doublons
    print()
    print("=" * 74)
    print("RUN 2 — même scraping relancé → doit classer en `inchangées`, aucun doublon (§17.5)")
    print("=" * 74)
    run2 = _execute_run(service, db, SOURCE, start, today)
    print(_fmt_run(run2))
    total_after = _count_offers(db)
    no_duplicate = total == total_after
    print(f"\n  Total offres avant/après : {total} / {total_after} → "
          f"{'✓ AUCUN doublon créé' if no_duplicate else '✗ DES DOUBLONS ONT ÉTÉ CRÉÉS'}")

    # =============================================================== Verdict
    print()
    print("=" * 74)
    verdict = (
        total > 0
        and run1.status in ("success", "partial_success")
        and no_duplicate
    )
    print("VERDICT :", "OUI — le code extrait bien les offres d'emploi." if verdict
          else "NON — aucune offre extraite, voir les erreurs ci-dessus.")
    print("=" * 74)

    sys.stdout.close()
    sys.stdout = sys.__stdout__
    return 0 if verdict else 1


if __name__ == "__main__":
    raise SystemExit(main())
