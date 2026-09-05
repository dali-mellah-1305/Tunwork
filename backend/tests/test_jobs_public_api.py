"""Tests d'integration des routes publiques /api/jobs (candidats, sans authentification)."""

from datetime import datetime, timezone

from app.models_mongo.counters import next_id


def _insert_offer(db, **overrides):
    now = datetime.now(timezone.utc)
    document = {
        "_id": next_id(db, "job_offers"),
        "title": "Developpeur Python",
        "company_name": "ACME",
        "description_html": "<p>Texte</p>",
        "description_text": "Texte",
        "category": "Informatique",
        "location": "Tunis",
        "contract_type": "CDI",
        "experience_level": "2-5 ans",
        "education_level": "Bac+5",
        "skills": ["Python"],
        "publication_date": "2026-08-20",
        "expiration_date": None,
        "source": "tunijobs",
        "source_url": "https://example.com/jobs/1",
        "source_reference": None,
        "external_id": None,
        "dedup_key": f"url:https://example.com/jobs/{overrides.get('_id', 'x')}",
        "status": "ACTIVE",
        "admin_locked_fields": [],
        "last_seen_at": now,
        "scraped_at": now,
        "created_at": now,
        "updated_at": now,
    }
    document.update(overrides)
    db.job_offers.insert_one(document)
    return document


def test_list_jobs_only_returns_active_offers(client, db_session):
    active = _insert_offer(db_session, title="Offre active")
    _insert_offer(db_session, title="Offre inactive", status="INACTIVE", dedup_key="url:2")
    _insert_offer(db_session, title="Offre expiree", status="EXPIRED", dedup_key="url:3")

    response = client.get("/api/jobs")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == active["title"]


def test_get_job_detail_hides_inactive_offer(client, db_session):
    inactive = _insert_offer(db_session, status="INACTIVE", dedup_key="url:inactive")

    response = client.get(f"/api/jobs/{inactive['_id']}")

    assert response.status_code == 404


def test_get_job_detail_returns_active_offer(client, db_session):
    active = _insert_offer(db_session, dedup_key="url:active")

    response = client.get(f"/api/jobs/{active['_id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == active["title"]
    assert "admin_locked_fields" not in body  # jamais expose au candidat


def test_list_jobs_pagination(client, db_session):
    for index in range(3):
        _insert_offer(db_session, title=f"Offre {index}", dedup_key=f"url:{index}")

    response = client.get("/api/jobs", params={"page": 1, "page_size": 2})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2


def test_job_categories_are_dynamic_not_hardcoded(client, db_session):
    _insert_offer(db_session, category="Informatique", dedup_key="url:a")
    _insert_offer(db_session, category="Finance", dedup_key="url:b")
    _insert_offer(db_session, category=None, dedup_key="url:c")

    response = client.get("/api/job-categories")

    assert response.status_code == 200
    assert response.json() == ["Finance", "Informatique"]


def test_list_jobs_filters_by_category(client, db_session):
    _insert_offer(db_session, category="Informatique", dedup_key="url:a")
    _insert_offer(db_session, category="Finance", dedup_key="url:b")

    response = client.get("/api/jobs", params={"category": "Finance"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["category"] == "Finance"


def test_all_sources_are_listed_together(client, db_session):
    """Vue candidat multi-sources : aucune source n'en masque une autre.

    Remplace les anciens tests de `PUBLIC_SOURCE_PRIORITY`, qui verrouillaient
    la regle inverse (une seule source visible a la fois). Ce masquage privait
    les candidats de la majorite des offres - voir la note en tete de
    `job_offer_service.py`.
    """
    _insert_offer(db_session, title="Offre TuniJobs", source="tunijobs", dedup_key="url:tj")
    _insert_offer(db_session, title="Offre TunisieTravail", source="tunisietravail", dedup_key="url:tt")
    _insert_offer(db_session, title="Offre Keejob", source="keejob", dedup_key="url:kj")

    response = client.get("/api/jobs")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert {item["source"] for item in body["items"]} == {"tunijobs", "tunisietravail", "keejob"}


def test_status_filter_applies_per_source(client, db_session):
    """Le statut reste le seul filtre non negociable, source par source."""
    _insert_offer(db_session, title="TuniJobs expiree", source="tunijobs", status="EXPIRED", dedup_key="url:tj")
    _insert_offer(db_session, title="Offre TunisieTravail", source="tunisietravail", dedup_key="url:tt")

    response = client.get("/api/jobs")

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["source"] == "tunisietravail"


def test_categories_aggregate_every_source(client, db_session):
    """Chaque categorie proposee correspond a au moins une offre listable.

    Regression : quand seule TuniJobs etait exposee, ce filtre etait
    systematiquement vide, car TuniJobs ne publie aucune categorie et Keejob -
    la seule source qui renseigne `category` - etait masquee.
    """
    _insert_offer(db_session, source="tunijobs", category=None, dedup_key="url:tj")
    _insert_offer(db_session, source="keejob", category="informatique / telecoms", dedup_key="url:kj")
    _insert_offer(db_session, source="tunisietravail", category="banque / finance", dedup_key="url:tt")

    response = client.get("/api/job-categories")

    assert response.status_code == 200
    assert response.json() == ["banque / finance", "informatique / telecoms"]


def test_every_listed_category_returns_at_least_one_offer(client, db_session):
    """Verrouille l'invariant qui liait categories et listing (ex-'follow the displayed source')."""
    _insert_offer(db_session, source="keejob", category="informatique / telecoms", dedup_key="url:kj")
    _insert_offer(db_session, source="tunisietravail", category="banque / finance", dedup_key="url:tt")

    for category in client.get("/api/job-categories").json():
        response = client.get("/api/jobs", params={"category": category})

        assert response.status_code == 200
        assert response.json()["total"] >= 1, f"categorie proposee sans resultat : {category}"


def test_offer_detail_is_reachable_whatever_the_source(client, db_session):
    _insert_offer(db_session, source="tunijobs", dedup_key="url:tj")
    other = _insert_offer(db_session, title="Offre TunisieTravail", source="tunisietravail", dedup_key="url:tt")

    response = client.get(f"/api/jobs/{other['_id']}")

    assert response.status_code == 200
    assert response.json()["source"] == "tunisietravail"


def test_public_read_path_does_not_sanitize_it_relies_on_write_time_guarantee(client, db_session):
    """Documente ou vit reellement la garantie XSS : a l'ecriture, jamais a la lecture.

    Corrige un test precedent tautologique (il n'inserait jamais de HTML
    dangereux, donc ne pouvait pas echouer meme si la sanitization etait
    cassee - voir scraping_audit_report.md section 7 LOW). Ce test insere
    directement en base du HTML non assaini (en contournant volontairement
    job_offer_service/le pipeline de scraping, les deux seuls endroits ou la
    sanitization a lieu - voir test_scraping_sanitize.py et
    test_admin_jobs_api.py::test_admin_edit_sanitizes_description_html) pour
    prouver explicitement que GET /jobs/{id} est un pass-through : il ne
    "nettoie" rien apres coup. Si un jour un chemin d'ecriture oublie
    d'appeler sanitize_html(), ce test ne le detectera PAS - c'est exactement
    le point : la garantie doit etre testee a l'ecriture, pas ici.
    """
    dangerous_html = "<p>Texte</p><script>alert(1)</script><img src=x onerror=alert(2)>"
    offer = _insert_offer(db_session, description_html=dangerous_html, dedup_key="url:unsafe-in-db")

    response = client.get(f"/api/jobs/{offer['_id']}")

    assert response.json()["description_html"] == dangerous_html
