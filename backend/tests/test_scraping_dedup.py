"""Tests de deduplication : cle de calcul (dedup.py) et upsert (repository.py)."""

from datetime import date

from app.services.scraping.dedup import compute_dedup_key
from app.services.scraping.repository import OUTCOME_NEW, OUTCOME_UNCHANGED, OUTCOME_UPDATED, upsert_offer


def _normalized(**overrides):
    base = {
        "title": "Développeur Python",
        "company_name": "ACME",
        "description_html": "<p>Texte</p>",
        "description_text": "Texte",
        "category": "Informatique",
        "location": "Tunis",
        "contract_type": "CDI",
        "experience_level": "2-5 ans",
        "education_level": "Bac+5",
        "skills": ["Python"],
        "publication_date": date(2026, 8, 20),
        "expiration_date": None,
        "source": "tunijobs",
        "source_url": "https://example.com/jobs/1",
        "source_reference": None,
        "external_id": None,
    }
    base.update(overrides)
    return base


def test_dedup_key_prefers_external_id_over_everything():
    normalized = _normalized(external_id="EXT-42", source_reference="REF-1")
    assert compute_dedup_key(normalized) == "external:ext-42"


def test_dedup_key_prefers_reference_over_url():
    normalized = _normalized(source_reference="REF-1")
    assert compute_dedup_key(normalized) == "reference:ref-1"


def test_dedup_key_falls_back_to_canonical_url():
    normalized = _normalized()
    assert compute_dedup_key(normalized) == "url:https://example.com/jobs/1"


def test_dedup_key_falls_back_to_fingerprint_without_url_or_ids():
    normalized = _normalized(source_url="")
    key = compute_dedup_key(normalized)
    assert key.startswith("fingerprint:")
    # Deterministe : les memes champs redonnent toujours la meme cle.
    assert key == compute_dedup_key(_normalized(source_url=""))


def test_dedup_key_never_uses_title_alone():
    same_title_different_company = _normalized(source_url="", company_name="Autre Entreprise")
    assert compute_dedup_key(_normalized(source_url="")) != compute_dedup_key(same_title_different_company)


def test_upsert_offer_same_offer_twice_creates_single_document(db_session):
    normalized = _normalized()

    _, outcome_1 = upsert_offer(db_session, normalized)
    _, outcome_2 = upsert_offer(db_session, normalized)

    assert outcome_1 == OUTCOME_NEW
    assert outcome_2 == OUTCOME_UNCHANGED
    assert db_session.job_offers.count_documents({}) == 1


def test_upsert_offer_updates_changed_fields_without_duplicating(db_session):
    upsert_offer(db_session, _normalized())
    offer, outcome = upsert_offer(db_session, _normalized(title="Développeur Python Senior"))

    assert outcome == OUTCOME_UPDATED
    assert offer.title == "Développeur Python Senior"
    assert db_session.job_offers.count_documents({}) == 1


def test_expire_outdated_offers_flips_only_past_expiration_dates(db_session):
    """Passe d'expiration de fin de run (plan_scraping.md section 18)."""
    from datetime import timedelta

    from app.services.scraping.repository import expire_outdated_offers

    past = (date.today() - timedelta(days=1)).isoformat()
    future = (date.today() + timedelta(days=30)).isoformat()

    upsert_offer(db_session, _normalized(source_url="https://example.com/jobs/past", expiration_date=date.today() - timedelta(days=1)))
    upsert_offer(db_session, _normalized(source_url="https://example.com/jobs/future", expiration_date=date.today() + timedelta(days=30)))
    upsert_offer(db_session, _normalized(source_url="https://example.com/jobs/nodate", expiration_date=None))

    expired_count = expire_outdated_offers(db_session)

    assert expired_count == 1
    statuses = {d["source_url"]: d["status"] for d in db_session.job_offers.find({})}
    assert statuses["https://example.com/jobs/past"] == "EXPIRED"
    assert statuses["https://example.com/jobs/future"] == "ACTIVE"
    # Une offre sans date d'expiration n'expire jamais automatiquement.
    assert statuses["https://example.com/jobs/nodate"] == "ACTIVE"


def test_expire_outdated_offers_never_touches_admin_locked_status(db_session):
    from datetime import timedelta

    from app.services.scraping.repository import expire_outdated_offers

    offer, _ = upsert_offer(
        db_session,
        _normalized(source_url="https://example.com/jobs/locked", expiration_date=date.today() - timedelta(days=5)),
    )
    db_session.job_offers.update_one({"_id": offer.id}, {"$set": {"admin_locked_fields": ["status"]}})

    expired_count = expire_outdated_offers(db_session)

    assert expired_count == 0
    assert db_session.job_offers.find_one({"_id": offer.id})["status"] == "ACTIVE"


def test_upsert_offer_respects_admin_locked_fields(db_session):
    created, _ = upsert_offer(db_session, _normalized())
    db_session.job_offers.update_one(
        {"_id": created.id},
        {"$set": {"title": "Titre corrige par un admin", "admin_locked_fields": ["title"]}},
    )

    offer, outcome = upsert_offer(db_session, _normalized(title="Titre venant du site source"))

    assert offer.title == "Titre corrige par un admin"  # jamais ecrase
    assert outcome in (OUTCOME_UPDATED, OUTCOME_UNCHANGED)
