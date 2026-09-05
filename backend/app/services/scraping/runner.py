"""Orchestration d'un run de scraping (voir plan_scraping.md sections 3, 8, 9, 14).

`ScrapingService.start()` demarre un thread demon (pas de Celery/Redis, voir
plan section 22) qui ouvre sa PROPRE connexion Mongo (`get_database()`),
jamais celle injectee par la requete FastAPI qui a declenche le run : cette
derniere n'est garantie valide que pour la duree du cycle de vie de la
requete HTTP, largement plus courte qu'un scraping complet.

Le thread garantit qu'un run se termine TOUJOURS avec un statut final (voir
`_execute`, try/except/finally implicite via `failure` + `finally`-like flux)
meme sur exception inattendue - sans quoi le verrou anti-concurrence par
source resterait bloque indefiniment.
"""

from __future__ import annotations

import logging
import threading
from datetime import date
from typing import List, Optional, Tuple

from pymongo.database import Database

from app.core.config import settings
from app.database.mongo import get_database
from app.models_mongo.scraping_run import (
    STATUS_FAILED,
    STATUS_PARTIAL_SUCCESS,
    STATUS_SUCCESS,
    ScrapingRun,
)
from app.services.scraping import notifications, repository
from app.services.scraping.base import RawOffer, ScrapingSource
from app.services.scraping.browser import FallbackFetcher
from app.services.scraping.dedup import compute_dedup_key
from app.services.scraping.errors import (
    NetworkError,
    ParsingError,
    RateLimitError,
    ScrapingError,
    ScrapingTimeoutError,
    SourceBlockedError,
    SourceUnavailableError,
    UnexpectedStructureError,
)
from app.services.scraping.http import HttpFetcher
from app.services.scraping.normalizer import normalize_offer, parse_flexible_date
from app.services.scraping.sources import SOURCE_REGISTRY, get_source

logger = logging.getLogger("tunwork.scraping")

# Nombre de pages de listing consecutives, plus anciennes que la date de
# debut demandee, tolerees avant d'arreter la pagination (une offre "epinglee"
# ou mal datee ne doit pas interrompre le crawl prematurement).
EARLY_STOP_TOLERANCE = 2

_OFFER_LEVEL_ERRORS: Tuple[type, ...] = (
    NetworkError,
    ScrapingTimeoutError,
    RateLimitError,
    ParsingError,
    UnexpectedStructureError,
)


def _within_requested_period(
    publication_date: Optional[date], start: Optional[date], end: Optional[date]
) -> bool:
    """Decide si une offre normalisee doit etre persistee au vu de la periode demandee.

    Bornes inclusives (`start <= publication_date <= end`), comparees a la
    date exacte issue de la normalisation (JSON-LD en priorite), jamais a
    l'estimation grossiere du listing utilisee uniquement pour l'arret
    anticipe de la pagination.

    Si aucune periode n'est demandee (`start` et `end` tous deux `None`),
    rien ne peut etre "hors periode" : l'offre passe, date connue ou non.
    En revanche, des qu'une periode est demandee, une offre dont la date est
    impossible a determiner de facon fiable n'est PLUS supposee y appartenir
    par defaut - elle est exclue, comme une date effectivement hors bornes
    (revirement demande explicitement : mieux vaut ne pas persister une
    offre non datee que risquer de l'attribuer a tort a la periode choisie).
    """
    if start is None and end is None:
        return True
    if publication_date is None:
        return False
    if start and publication_date < start:
        return False
    if end and publication_date > end:
        return False
    return True


def _final_status(run: ScrapingRun) -> str:
    if run.offers_failed == 0:
        return STATUS_SUCCESS
    successes = run.offers_created + run.offers_updated + run.offers_unchanged + run.duplicates_found
    return STATUS_PARTIAL_SUCCESS if successes > 0 else STATUS_FAILED


def _describe_failure(exc: Exception) -> Tuple[str, str]:
    """Message admin generique (jamais de detail technique brut, voir plan section 11).

    Le detail complet de `exc` est deja journalise (`logger.exception`/`logger.warning`)
    au point ou l'erreur a ete levee, dans `http.py` ou ci-dessous.
    """
    if isinstance(exc, SourceBlockedError):
        return "Source protegee par un challenge anti-bot (Cloudflare).", "SourceBlockedError"
    if isinstance(exc, UnexpectedStructureError):
        return (
            "La structure du site source a change : les offres n'ont pas pu etre extraites.",
            "UnexpectedStructureError",
        )
    if isinstance(exc, SourceUnavailableError):
        return "Le site source est actuellement inaccessible.", "SourceUnavailableError"
    if isinstance(exc, (NetworkError, ScrapingTimeoutError)):
        return "Erreur reseau persistante lors de l'acces au site source.", type(exc).__name__
    return "Une erreur inattendue est survenue pendant le scraping.", type(exc).__name__


class ScrapingService:
    """Point d'entree unique du scraping, utilise par les routes admin."""

    def start(
        self,
        db: Database,
        source_slug: str,
        period_mode: str,
        requested_start_date: Optional[date],
        requested_end_date: Optional[date],
        created_by: int,
    ) -> ScrapingRun:
        if source_slug not in SOURCE_REGISTRY:
            raise KeyError(f"Source de scraping inconnue : {source_slug}")

        run = repository.start_run(
            db, source_slug, period_mode, requested_start_date, requested_end_date, created_by
        )
        thread = threading.Thread(
            target=self._execute,
            args=(source_slug, run.id, requested_start_date, requested_end_date),
            name=f"scraping-{source_slug}-{run.id}",
            daemon=True,
        )
        thread.start()
        return run

    def _execute(
        self,
        source_slug: str,
        run_id: int,
        requested_start_date: Optional[date],
        requested_end_date: Optional[date],
    ) -> None:
        db = get_database()
        source = get_source(source_slug)
        logger.info("scraping.run.start run_id=%s source=%s", run_id, source_slug)

        seen_keys: set = set()
        consecutive_old_pages = 0
        failure: Optional[Exception] = None

        try:
            with FallbackFetcher() as fetcher:
                for page in source.iter_listing_pages(fetcher, settings.SCRAPING_MAX_PAGES):
                    repository.increment_run_counters(db, run_id, pages_processed=1)
                    raw_offers = source.parse_listing(page.html)
                    if raw_offers:
                        repository.increment_run_counters(db, run_id, offers_found=len(raw_offers))

                    page_dates: List[date] = []
                    for raw in raw_offers:
                        approx_date = parse_flexible_date(raw.publication_date_raw)
                        if approx_date:
                            page_dates.append(approx_date)
                        self._process_offer(
                            db, run_id, source, fetcher, raw, seen_keys,
                            requested_start_date, requested_end_date,
                        )

                    if requested_start_date and page_dates and max(page_dates) < requested_start_date:
                        consecutive_old_pages += 1
                        if consecutive_old_pages >= EARLY_STOP_TOLERANCE:
                            logger.info(
                                "scraping.run.early_stop run_id=%s page=%s", run_id, page.page_number
                            )
                            break
                    else:
                        consecutive_old_pages = 0
        except ScrapingError as exc:
            failure = exc
        except Exception as exc:  # noqa: BLE001 - filet de securite : le run doit toujours se cloturer
            logger.exception("scraping.run.unexpected_error run_id=%s", run_id)
            failure = exc

        if failure is None:
            # Passe d'expiration de fin de run (plan_scraping.md section 18) :
            # uniquement sur un run qui a effectivement vu la source, sinon une
            # panne reseau ferait expirer des offres encore valides.
            expired = repository.expire_outdated_offers(db, source_slug)
            if expired:
                logger.info(
                    "scraping.run.expired_offers run_id=%s source=%s count=%s",
                    run_id, source_slug, expired,
                )

        run_state = repository.get_run(db, run_id)
        assert run_state is not None

        if failure is not None:
            outcome_status = STATUS_FAILED
            error_message, error_type = _describe_failure(failure)
            repository.append_run_error(db, run_id, error_message)
        else:
            outcome_status = _final_status(run_state)
            error_message, error_type = "", ""

        finished_run = repository.finish_run(db, run_id, outcome_status)

        if outcome_status == STATUS_FAILED:
            if not error_message:
                error_message, error_type = finished_run.last_error or "Echec du scraping.", "ScrapingError"
            notifications.notify_run_failed(db, finished_run, source.label, error_message, error_type)
        elif outcome_status == STATUS_PARTIAL_SUCCESS:
            notifications.notify_run_partial_success(db, finished_run, source.label)

        logger.info(
            "scraping.run.finished run_id=%s status=%s created=%s updated=%s duplicates=%s failed=%s",
            run_id, outcome_status, finished_run.offers_created, finished_run.offers_updated,
            finished_run.duplicates_found, finished_run.offers_failed,
        )

    def _process_offer(
        self,
        db: Database,
        run_id: int,
        source: ScrapingSource,
        fetcher: HttpFetcher,
        raw: RawOffer,
        seen_keys: set,
        requested_start_date: Optional[date] = None,
        requested_end_date: Optional[date] = None,
    ) -> None:
        try:
            if source.needs_detail(raw):
                detail = fetcher.get(raw.source_url)
                if detail.status_code >= 400:
                    raise ParsingError(f"HTTP {detail.status_code} sur la page detail")
                raw = source.parse_detail(detail.text, raw)

            normalized = normalize_offer(raw)

            if not _within_requested_period(
                normalized.get("publication_date"), requested_start_date, requested_end_date
            ):
                repository.increment_run_counters(db, run_id, offers_out_of_range=1)
                return

            key = (normalized["source"], compute_dedup_key(normalized))
            if key in seen_keys:
                repository.increment_run_counters(db, run_id, duplicates_found=1)
                return
            seen_keys.add(key)

            _, outcome = repository.upsert_offer(db, normalized)
            counter_name = {
                repository.OUTCOME_NEW: "offers_created",
                repository.OUTCOME_UPDATED: "offers_updated",
                repository.OUTCOME_UNCHANGED: "offers_unchanged",
            }[outcome]
            repository.increment_run_counters(db, run_id, **{counter_name: 1})
        except _OFFER_LEVEL_ERRORS as exc:
            repository.increment_run_counters(db, run_id, offers_failed=1)
            label = raw.title[:80] if raw.title else raw.source_url
            repository.append_run_error(db, run_id, f"{label}: {exc}")
            logger.warning("scraping.offer_failed run_id=%s url=%s error=%s", run_id, raw.source_url, exc)
