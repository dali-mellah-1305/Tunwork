"""Tests d'orchestration d'un run de scraping : erreurs, statuts, notifications, concurrence.

`ScrapingService._execute` est appele directement (jamais `.start()`, qui
demarre un thread) pour rester deterministe. `get_database`/`HttpFetcher`
sont monkeypatches vers la base de test et un `FakeFetcher` : aucun test ici
ne touche le reseau reel.
"""

from datetime import date

from app.models_mongo.scraping_run import STATUS_FAILED, STATUS_PARTIAL_SUCCESS, STATUS_SUCCESS
from app.services.scraping import notifications, repository, runner
from app.services.scraping.base import RawOffer
from app.services.scraping.errors import NetworkError, SourceBlockedError, SourceUnavailableError
from app.services.scraping.runner import ScrapingService
from app.services.scraping.sources.tunijobs import TuniJobsSource
from tests.scraping_helpers import FakeFetcher, read_fixture


class _FetcherFactory:
    """Ignore les arguments du constructeur `HttpFetcher(...)` et retourne un fetcher fige."""

    def __init__(self, fetcher):
        self._fetcher = fetcher

    def __call__(self, *_args, **_kwargs):
        return self._fetcher


def _patch_db_and_fetcher(monkeypatch, db_session, fetcher):
    monkeypatch.setattr(runner, "get_database", lambda: db_session)
    monkeypatch.setattr(runner, "FallbackFetcher", _FetcherFactory(fetcher))


def _start_run(db_session, source="tunijobs"):
    return repository.start_run(db_session, source, "today", date.today(), date.today(), created_by=1)


def test_source_blocked_marks_run_failed_and_notifies_admin(db_session, monkeypatch):
    run = _start_run(db_session)
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": SourceBlockedError("bloque"),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, date.today(), date.today())

    finished = repository.get_run(db_session, run.id)
    assert finished.status == STATUS_FAILED
    assert finished.finished_at is not None
    assert "Cloudflare" in finished.last_error

    items, total = notifications.list_notifications(db_session, 1, 10)
    assert total == 1
    assert items[0].level == "error"
    assert items[0].context["error_type"] == "SourceBlockedError"


def test_source_unavailable_marks_run_failed(db_session, monkeypatch):
    run = _start_run(db_session)
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": SourceUnavailableError("panne"),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, date.today(), date.today())

    finished = repository.get_run(db_session, run.id)
    assert finished.status == STATUS_FAILED


def test_run_fails_when_first_page_is_unexpectedly_empty(db_session, monkeypatch):
    """Un 200 avec zero offre sur la premiere page est un changement de structure, pas un succes (plan section 12)."""
    run = _start_run(db_session)
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": (200, read_fixture("broken_listing.html")),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, date.today(), date.today())

    finished = repository.get_run(db_session, run.id)
    assert finished.status == STATUS_FAILED


def test_partial_success_when_some_offers_fail(db_session, monkeypatch):
    run = _start_run(db_session)
    listing_html = read_fixture("tunijobs_listing.html")
    detail_html = read_fixture("tunijobs_detail.html")
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": (200, listing_html),
        "https://www.tunijobs.com/jobs?page=2": (200, read_fixture("broken_listing.html")),
        "https://www.tunijobs.com/company/backoff-solutions/jobs/backoff-solutions-support-commercial": (
            200, detail_html,
        ),
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": NetworkError("timeout"),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, None, None)

    finished = repository.get_run(db_session, run.id)
    assert finished.status == STATUS_PARTIAL_SUCCESS
    assert finished.offers_found == 2
    assert finished.offers_created == 1
    assert finished.offers_failed == 1

    items, total = notifications.list_notifications(db_session, 1, 10)
    assert total == 1
    assert items[0].level == "warning"


def test_run_success_when_every_offer_succeeds(db_session, monkeypatch):
    run = _start_run(db_session)
    listing_html = read_fixture("tunijobs_listing.html")
    detail_html = read_fixture("tunijobs_detail.html")
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": (200, listing_html),
        "https://www.tunijobs.com/jobs?page=2": (200, read_fixture("broken_listing.html")),
        "https://www.tunijobs.com/company/backoff-solutions/jobs/backoff-solutions-support-commercial": (
            200, detail_html,
        ),
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": (200, detail_html),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, None, None)

    finished = repository.get_run(db_session, run.id)
    assert finished.status == STATUS_SUCCESS
    assert finished.offers_failed == 0
    assert finished.offers_created == 2
    assert db_session.job_offers.count_documents({}) == 2

    # Aucune notification en cas de succes complet.
    _items, total = notifications.list_notifications(db_session, 1, 10)
    assert total == 0


def test_rescraping_same_offers_does_not_duplicate(db_session, monkeypatch):
    run_1 = _start_run(db_session)
    listing_html = read_fixture("tunijobs_listing.html")
    detail_html = read_fixture("tunijobs_detail.html")
    responses = {
        "https://www.tunijobs.com/jobs?page=1": (200, listing_html),
        "https://www.tunijobs.com/jobs?page=2": (200, read_fixture("broken_listing.html")),
        "https://www.tunijobs.com/company/backoff-solutions/jobs/backoff-solutions-support-commercial": (
            200, detail_html,
        ),
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": (200, detail_html),
    }
    _patch_db_and_fetcher(monkeypatch, db_session, FakeFetcher(dict(responses)))
    ScrapingService()._execute("tunijobs", run_1.id, None, None)
    assert db_session.job_offers.count_documents({}) == 2

    run_2 = _start_run(db_session)
    _patch_db_and_fetcher(monkeypatch, db_session, FakeFetcher(dict(responses)))
    ScrapingService()._execute("tunijobs", run_2.id, None, None)

    finished_2 = repository.get_run(db_session, run_2.id)
    assert db_session.job_offers.count_documents({}) == 2  # toujours 2, jamais de doublon
    assert finished_2.offers_unchanged == 2
    assert finished_2.offers_created == 0


def test_offers_outside_requested_period_are_not_persisted(db_session, monkeypatch):
    """Corrige l'ecart CRITICAL de l'audit : la periode doit exclure les offres, pas seulement arreter la pagination."""
    run = _start_run(db_session)
    listing_html = read_fixture("tunijobs_listing.html")
    detail_html = read_fixture("tunijobs_detail.html")  # datePosted JSON-LD = 2026-08-20
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": (200, listing_html),
        "https://www.tunijobs.com/jobs?page=2": (200, read_fixture("broken_listing.html")),
        "https://www.tunijobs.com/company/backoff-solutions/jobs/backoff-solutions-support-commercial": (
            200, detail_html,
        ),
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": (200, detail_html),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    # Periode qui exclut explicitement le 2026-08-20 renvoye par le JSON-LD.
    ScrapingService()._execute("tunijobs", run.id, date(2026, 8, 25), date(2026, 8, 29))

    finished = repository.get_run(db_session, run.id)
    assert finished.offers_out_of_range == 2
    assert finished.offers_created == 0
    assert finished.offers_failed == 0
    assert finished.status == STATUS_SUCCESS  # exclusion par date n'est jamais un echec
    assert db_session.job_offers.count_documents({}) == 0


def test_offer_without_date_is_excluded_when_a_period_is_requested(db_session, monkeypatch):
    """Une periode explicite exige une date fiable : une offre non datee n'est plus supposee y appartenir.

    Revirement assume par rapport au comportement precedent (offre non datee
    jamais exclue) : mieux vaut ne pas persister une offre dont on ne peut
    pas verifier qu'elle appartient bien a la periode demandee.
    """
    run = _start_run(db_session)
    service = ScrapingService()
    source = TuniJobsSource()
    fetcher = FakeFetcher({})
    raw = RawOffer(
        title="Offre sans date",
        source_url="https://www.tunijobs.com/company/x/jobs/y",
        source="tunijobs",
        description_html="<p>déjà complète, pas de detail necessaire</p>",
    )
    monkeypatch.setattr(source, "needs_detail", lambda _offer: False)

    service._process_offer(db_session, run.id, source, fetcher, raw, set(), date(2026, 1, 1), date(2026, 1, 2))

    finished = repository.get_run(db_session, run.id)
    assert finished.offers_out_of_range == 1
    assert finished.offers_created == 0
    assert db_session.job_offers.count_documents({}) == 0


def test_offer_without_date_is_kept_when_no_period_is_requested(db_session, monkeypatch):
    """Sans periode demandee (`start`/`end` tous deux `None`), une offre non datee reste acceptee."""
    run = _start_run(db_session)
    service = ScrapingService()
    source = TuniJobsSource()
    fetcher = FakeFetcher({})
    raw = RawOffer(
        title="Offre sans date",
        source_url="https://www.tunijobs.com/company/x/jobs/z",
        source="tunijobs",
        description_html="<p>déjà complète, pas de detail necessaire</p>",
    )
    monkeypatch.setattr(source, "needs_detail", lambda _offer: False)

    service._process_offer(db_session, run.id, source, fetcher, raw, set(), None, None)

    finished = repository.get_run(db_session, run.id)
    assert finished.offers_out_of_range == 0
    assert finished.offers_created == 1


def test_within_run_duplicate_offer_is_counted_and_not_persisted_twice(db_session):
    run = _start_run(db_session)
    detail_html = read_fixture("tunijobs_detail.html")
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": (200, detail_html),
    })
    source = TuniJobsSource()
    raw = RawOffer(
        title="Conseiller Immobilier Commercial (H/F)",
        source_url="https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier",
        source="tunijobs",
    )
    seen_keys: set = set()
    service = ScrapingService()

    service._process_offer(db_session, run.id, source, fetcher, raw, seen_keys, None, None)
    service._process_offer(db_session, run.id, source, fetcher, raw, seen_keys, None, None)

    finished = repository.get_run(db_session, run.id)
    assert finished.offers_created == 1
    assert finished.duplicates_found == 1
    assert db_session.job_offers.count_documents({}) == 1


def test_early_stop_pagination_after_consecutive_old_pages(db_session, monkeypatch):
    """L'arret anticipe (EARLY_STOP_TOLERANCE) doit reellement stopper la pagination, pas juste exister dans le code."""
    run = _start_run(db_session)
    listing_html = read_fixture("tunijobs_listing.html")  # offres approx. "il y a 9 jours" / "il y a un an"
    detail_html = read_fixture("tunijobs_detail.html")
    fetcher = FakeFetcher({
        "https://www.tunijobs.com/jobs?page=1": (200, listing_html),
        "https://www.tunijobs.com/jobs?page=2": (200, listing_html),
        # page 3 volontairement absente : si le code la demandait quand meme,
        # FakeFetcher leverait une AssertionError ("URL non prevue").
        "https://www.tunijobs.com/company/backoff-solutions/jobs/backoff-solutions-support-commercial": (
            200, detail_html,
        ),
        "https://www.tunijobs.com/company/gtsimmo/jobs/gtsimmo-conseiller-immobilier": (200, detail_html),
    })
    _patch_db_and_fetcher(monkeypatch, db_session, fetcher)

    ScrapingService()._execute("tunijobs", run.id, date.today(), None)

    finished = repository.get_run(db_session, run.id)
    assert finished.pages_processed == 2
    assert "https://www.tunijobs.com/jobs?page=3" not in fetcher.requested_urls
    # Les 2 offres de chaque page sont hors periode (datees du 2026-08-20 apres
    # fusion JSON-LD, alors que start_date=aujourd'hui) : jamais persistees.
    assert finished.offers_out_of_range == 4
    assert db_session.job_offers.count_documents({}) == 0


def test_within_requested_period_boundaries_are_inclusive():
    """Cas explicite de la demande : periode 25/08 -> 01/09/2026, bornes inclusives des deux cotes."""
    start, end = date(2026, 8, 25), date(2026, 9, 1)

    assert runner._within_requested_period(date(2026, 8, 24), start, end) is False
    assert runner._within_requested_period(date(2026, 8, 25), start, end) is True
    assert runner._within_requested_period(date(2026, 8, 28), start, end) is True
    assert runner._within_requested_period(date(2026, 9, 1), start, end) is True
    assert runner._within_requested_period(date(2026, 9, 2), start, end) is False


def test_cannot_start_two_runs_for_same_source_concurrently(db_session):
    repository.start_run(db_session, "tunijobs", "today", date.today(), date.today(), created_by=1)

    try:
        repository.start_run(db_session, "tunijobs", "today", date.today(), date.today(), created_by=1)
        assert False, "un second run actif aurait du etre refuse"
    except repository.RunAlreadyActiveError as exc:
        assert exc.active_run is not None
        assert exc.active_run.source == "tunijobs"


def test_reset_orphaned_running_runs_unblocks_the_lock(db_session):
    run = repository.start_run(db_session, "tunijobs", "today", date.today(), date.today(), created_by=1)

    reset_count = repository.reset_orphaned_running_runs(db_session)

    assert reset_count == 1
    orphaned = repository.get_run(db_session, run.id)
    assert orphaned.status == STATUS_FAILED
    # Le verrou est leve : un nouveau run peut demarrer.
    new_run = repository.start_run(db_session, "tunijobs", "today", date.today(), date.today(), created_by=1)
    assert new_run.id != run.id
