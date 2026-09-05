"""Tests d'integration des routes admin de gestion des offres (`/api/admin/jobs`).

Comble un vide signale par l'audit (`scraping_audit_report.md`, section 7, HIGH) :
ce router n'avait jusqu'ici aucun test, ni de securite ni fonctionnel, malgre
une route DELETE destructive et une route PATCH qui accepte du HTML libre
(`description_html`, cense etre assaini avant stockage).
"""

from datetime import datetime, timezone

from app.models_mongo.counters import next_id
from tests.scraping_helpers import register_and_login, register_and_login_as_admin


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
        "dedup_key": "url:https://example.com/jobs/1",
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


# ---------------------------------------------------------------------------
# Securite : 401 anonyme, 403 utilisateur standard, sur les 4 routes.
# ---------------------------------------------------------------------------


def test_list_jobs_requires_authentication(client):
    assert client.get("/api/admin/jobs").status_code == 401


def test_list_jobs_forbidden_for_regular_user(client, valid_payload):
    register_and_login(client, valid_payload)
    assert client.get("/api/admin/jobs").status_code == 403


def test_get_job_requires_authentication(client, db_session):
    offer = _insert_offer(db_session)
    assert client.get(f"/api/admin/jobs/{offer['_id']}").status_code == 401


def test_get_job_forbidden_for_regular_user(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login(client, valid_payload)
    assert client.get(f"/api/admin/jobs/{offer['_id']}").status_code == 403


def test_update_job_requires_authentication(client, db_session):
    offer = _insert_offer(db_session)
    assert client.patch(f"/api/admin/jobs/{offer['_id']}", json={"title": "x"}).status_code == 401


def test_update_job_forbidden_for_regular_user(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login(client, valid_payload)
    response = client.patch(f"/api/admin/jobs/{offer['_id']}", json={"title": "Pirate"})
    assert response.status_code == 403
    # L'offre n'a pas ete modifiee par l'utilisateur non autorise.
    assert db_session.job_offers.find_one({"_id": offer["_id"]})["title"] == "Developpeur Python"


def test_delete_job_requires_authentication(client, db_session):
    offer = _insert_offer(db_session)
    assert client.delete(f"/api/admin/jobs/{offer['_id']}").status_code == 401


def test_delete_job_forbidden_for_regular_user(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login(client, valid_payload)
    response = client.delete(f"/api/admin/jobs/{offer['_id']}")
    assert response.status_code == 403
    # L'offre existe toujours : l'utilisateur non autorise n'a rien pu supprimer.
    assert db_session.job_offers.find_one({"_id": offer["_id"]}) is not None


# ---------------------------------------------------------------------------
# Fonctionnel (admin) : list/filter/pagination, get, update, delete.
# ---------------------------------------------------------------------------


def test_admin_can_list_and_filter_jobs(client, db_session, valid_payload):
    _insert_offer(db_session, title="Offre Info", category="Informatique", dedup_key="url:1")
    _insert_offer(db_session, title="Offre Finance", category="Finance", dedup_key="url:2", status="INACTIVE")
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.get("/api/admin/jobs")
    assert response.status_code == 200
    body = response.json()
    # Contrairement a l'API publique, l'admin voit aussi les offres non-ACTIVE.
    assert body["total"] == 2

    filtered = client.get("/api/admin/jobs", params={"status": "INACTIVE"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["title"] == "Offre Finance"


def test_admin_can_filter_jobs_by_category_and_source_combined(client, db_session, valid_payload):
    _insert_offer(db_session, title="Offre A", category="Informatique", source="tunijobs", dedup_key="url:a")
    _insert_offer(db_session, title="Offre B", category="Informatique", source="keejob", dedup_key="url:b")
    _insert_offer(db_session, title="Offre C", category="Finance", source="tunijobs", dedup_key="url:c")
    register_and_login_as_admin(client, db_session, valid_payload)

    by_category = client.get("/api/admin/jobs", params={"category": "Informatique"})
    assert by_category.json()["total"] == 2

    by_source = client.get("/api/admin/jobs", params={"source": "tunijobs"})
    assert by_source.json()["total"] == 2

    combined = client.get("/api/admin/jobs", params={"category": "Informatique", "source": "tunijobs"})
    assert combined.status_code == 200
    assert combined.json()["total"] == 1
    assert combined.json()["items"][0]["title"] == "Offre A"


def test_admin_categories_lists_all_distinct_categories_regardless_of_status(client, db_session, valid_payload):
    _insert_offer(db_session, title="Offre A", category="Informatique", dedup_key="url:a", status="ACTIVE")
    _insert_offer(db_session, title="Offre B", category="Finance", dedup_key="url:b", status="INACTIVE")
    _insert_offer(db_session, title="Offre C", category=None, dedup_key="url:c")
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.get("/api/admin/jobs/categories")

    assert response.status_code == 200
    assert response.json() == ["Finance", "Informatique"]


def test_admin_categories_requires_admin(client, db_session, valid_payload):
    register_and_login(client, valid_payload)
    response = client.get("/api/admin/jobs/categories")
    assert response.status_code == 403


def test_admin_jobs_pagination(client, db_session, valid_payload):
    for index in range(3):
        _insert_offer(db_session, title=f"Offre {index}", dedup_key=f"url:{index}")
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.get("/api/admin/jobs", params={"page": 1, "page_size": 2})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2


def test_admin_can_get_job_detail(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.get(f"/api/admin/jobs/{offer['_id']}")

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == offer["title"]
    assert "admin_locked_fields" in body  # champ interne visible cote admin, jamais cote candidat


def test_get_nonexistent_job_returns_404(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)
    response = client.get("/api/admin/jobs/999999")
    assert response.status_code == 404


def test_admin_can_update_job_and_field_becomes_locked(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.patch(f"/api/admin/jobs/{offer['_id']}", json={"title": "Titre corrige par l'admin"})

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Titre corrige par l'admin"
    assert "title" in body["admin_locked_fields"]


def test_update_nonexistent_job_returns_404(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)
    response = client.patch("/api/admin/jobs/999999", json={"title": "x"})
    assert response.status_code == 404


def test_admin_can_toggle_job_status(client, db_session, valid_payload):
    offer = _insert_offer(db_session, status="ACTIVE")
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.patch(f"/api/admin/jobs/{offer['_id']}", json={"status": "INACTIVE"})

    assert response.status_code == 200
    assert response.json()["status"] == "INACTIVE"
    # Verifie qu'une offre desactivee par l'admin disparait bien de l'API publique.
    public_response = client.get(f"/api/jobs/{offer['_id']}")
    assert public_response.status_code == 404


def test_admin_edit_sanitizes_description_html(client, db_session, valid_payload):
    """Le chemin d'edition admin doit assainir au meme titre que le pipeline de scraping."""
    offer = _insert_offer(db_session)
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.patch(
        f"/api/admin/jobs/{offer['_id']}",
        json={"description_html": "<p>Texte propre</p><script>alert(1)</script><img src=x onerror=alert(2)>"},
    )

    assert response.status_code == 200
    stored = response.json()["description_html"]
    assert "<script" not in stored
    assert "onerror" not in stored
    assert "<p>Texte propre</p>" in stored

    # Persistance verifiee directement en base, pas seulement dans la reponse serialisee.
    document = db_session.job_offers.find_one({"_id": offer["_id"]})
    assert "<script" not in document["description_html"]
    assert "onerror" not in document["description_html"]


def test_admin_can_delete_job(client, db_session, valid_payload):
    offer = _insert_offer(db_session)
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.delete(f"/api/admin/jobs/{offer['_id']}")

    assert response.status_code == 204
    assert db_session.job_offers.find_one({"_id": offer["_id"]}) is None


def test_delete_nonexistent_job_returns_404(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)
    response = client.delete("/api/admin/jobs/999999")
    assert response.status_code == 404
