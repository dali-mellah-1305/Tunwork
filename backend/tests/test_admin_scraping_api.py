"""Tests d'integration des routes admin de scraping : securite, cycle de vie d'un run.

Le scraping reel n'est jamais declenche ici : `ScrapingService.start` est
monkeypatche pour ne pas spawner de thread ni toucher le reseau (le
comportement du thread lui-meme est teste dans test_scraping_run.py).
"""

from app.core.config import settings
from app.services.scraping import runner
from tests.scraping_helpers import register_and_login, register_and_login_as_admin

VALID_PAYLOAD = {
    "full_name": "Camille Moreau",
    "email": "camille@example.com",
    "password": "MotDePasse123",
    "password_confirm": "MotDePasse123",
    "accept_terms": True,
}


def test_start_scraping_requires_authentication(client):
    response = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})
    assert response.status_code == 401


def test_start_scraping_forbidden_for_regular_user(client, valid_payload):
    register_and_login(client, valid_payload)

    response = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})

    assert response.status_code == 403


def test_admin_can_list_sources(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.get("/api/admin/scraping/sources")

    assert response.status_code == 200
    slugs = {source["slug"] for source in response.json()}
    assert slugs == {"tunijobs", "tunisietravail", "keejob"}


def test_admin_can_start_scraping(client, db_session, valid_payload, monkeypatch):
    register_and_login_as_admin(client, db_session, valid_payload)
    # N'execute jamais le vrai scraping dans ce test d'integration API : seul
    # le contrat de la route (202, run cree, verrou) est verifie ici.
    monkeypatch.setattr(runner.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: None})())

    response = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})

    assert response.status_code == 202
    body = response.json()
    assert len(body["results"]) == 1
    assert body["results"][0]["source"] == "tunijobs"
    assert body["results"][0]["status"] == "running"
    assert isinstance(body["results"][0]["run_id"], int)
    assert body["results"][0]["error"] is None


def test_admin_can_start_scraping_on_multiple_sites_at_once(client, db_session, valid_payload, monkeypatch):
    """Selection multi-sites (checklist) : chaque site demarre son propre run independant."""
    register_and_login_as_admin(client, db_session, valid_payload)
    monkeypatch.setattr(runner.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: None})())

    response = client.post(
        "/api/admin/scraping/start",
        json={"sources": ["tunijobs", "keejob"], "period_mode": "today"},
    )

    assert response.status_code == 202
    results = response.json()["results"]
    assert {result["source"] for result in results} == {"tunijobs", "keejob"}
    assert all(result["status"] == "running" and result["run_id"] is not None for result in results)
    # Deux runs distincts, un par site : jamais fusionnes en un seul.
    assert len({result["run_id"] for result in results}) == 2


def test_start_scraping_requires_at_least_one_source(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.post("/api/admin/scraping/start", json={"sources": [], "period_mode": "today"})

    assert response.status_code == 422


def test_admin_cannot_start_two_runs_for_same_source(client, db_session, valid_payload, monkeypatch):
    register_and_login_as_admin(client, db_session, valid_payload)
    monkeypatch.setattr(runner.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: None})())

    first = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})
    second = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})

    assert first.status_code == 202
    assert second.status_code == 202  # la requete reussit toujours : l'echec est porte par le resultat du site
    second_result = second.json()["results"][0]
    assert second_result["run_id"] is None
    assert second_result["error"]


def test_conflict_on_one_site_does_not_block_the_others(client, db_session, valid_payload, monkeypatch):
    """Un site deja actif ne doit jamais empecher les autres sites selectionnes de demarrer."""
    register_and_login_as_admin(client, db_session, valid_payload)
    monkeypatch.setattr(runner.threading, "Thread", lambda *a, **k: type("T", (), {"start": lambda self: None})())
    client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})

    response = client.post(
        "/api/admin/scraping/start",
        json={"sources": ["tunijobs", "keejob"], "period_mode": "today"},
    )

    assert response.status_code == 202
    by_source = {result["source"]: result for result in response.json()["results"]}
    assert by_source["tunijobs"]["error"] is not None
    assert by_source["tunijobs"]["run_id"] is None
    assert by_source["keejob"]["error"] is None
    assert by_source["keejob"]["run_id"] is not None


def test_start_scraping_rejects_invalid_period(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.post(
        "/api/admin/scraping/start",
        json={
            "sources": ["tunijobs"],
            "period_mode": "custom",
            "start_date": "2026-08-20",
            "end_date": "2026-08-01",
        },
    )

    assert response.status_code == 422


def test_start_scraping_returns_503_when_disabled(client, db_session, valid_payload, monkeypatch):
    """Corrige l'ecart signale par l'audit : SCRAPING_ENABLED etait declare mais jamais lu."""
    register_and_login_as_admin(client, db_session, valid_payload)
    monkeypatch.setattr(settings, "SCRAPING_ENABLED", False)

    response = client.post("/api/admin/scraping/start", json={"sources": ["tunijobs"], "period_mode": "today"})

    assert response.status_code == 503


def test_start_scraping_rejects_unknown_source(client, db_session, valid_payload):
    register_and_login_as_admin(client, db_session, valid_payload)

    response = client.post(
        "/api/admin/scraping/start", json={"sources": ["site_inconnu"], "period_mode": "today"}
    )

    assert response.status_code == 404


def test_list_runs_requires_admin(client, valid_payload):
    register_and_login(client, valid_payload)
    response = client.get("/api/admin/scraping/runs")
    assert response.status_code == 403


def test_notifications_require_admin(client, valid_payload):
    register_and_login(client, valid_payload)
    response = client.get("/api/admin/scraping/notifications")
    assert response.status_code == 403
