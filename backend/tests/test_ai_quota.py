"""Quota de generations IA : 3 essais / 24h glissantes, par profil ET par appareil.

Voir 3_Essaies.md. Couvre les scenarios A a O de la section J du plan.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest

from fastapi.testclient import TestClient

from app.core.config import settings
from app.database import get_db
from app.main import app
from app.services.ai import service as ai_service


@pytest.fixture(autouse=True)
def configured_mock_ai(monkeypatch):
    # Quota scenarios stub improve() below, so provider availability must be
    # explicit too instead of depending on credentials from a developer .env.
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


def _seed(client, cv_id: int, **overrides) -> None:
    body = {
        "first_name": "Camille",
        "last_name": "Moreau",
        "email": "camille@example.com",
        "phone": "0612345678",
        "headline": "Developpeuse Backend",
        "city": "Lyon",
        "professional_summary": "Developpeuse backend specialisee sur les API de facturation.",
    }
    body.update(overrides)
    client.patch("/api/cv/{0}".format(cv_id), json=body)


def _improve_content_payload():
    return {"sections": ["summary"], "options": ["summary"]}


def _fake_improve_result():
    return ([{"id": "ai_1", "target": "summary", "before": "", "after": "Texte propose.", "auto_applicable": False}], [])


def _extra_client(db_session) -> TestClient:
    """Un second client independant (cookies separes = appareil separe), meme base."""

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


# ==========================================================================
# Cas A, B, C, I - improve/content (un seul endpoint, cf. plan etape 7)
# ==========================================================================


def test_case_a_first_generation_leaves_two_attempts(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

    assert response.status_code == 200
    assert response.json()["quota"] == {"limit": 3, "remaining": 2, "next_available_at": None}


def test_case_b_three_generations_same_profile_and_device(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    remaining_sequence = []
    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        for _ in range(3):
            response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())
            assert response.status_code == 200
            remaining_sequence.append(response.json()["quota"]["remaining"])

    assert remaining_sequence == [2, 1, 0]


def test_case_c_fourth_generation_blocked_before_any_ai_call(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()) as mock_improve:
        for _ in range(3):
            assert client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()).status_code == 200
        assert mock_improve.call_count == 3

        response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

        # Aucun appel supplementaire au fournisseur IA : le refus a lieu
        # strictement avant, aucun token n'est consomme.
        assert mock_improve.call_count == 3

    assert response.status_code == 429
    body = response.json()
    assert body["reason"] == "RATE_LIMIT_REACHED"
    assert body["quota"] == {"limit": 3, "remaining": 0, "next_available_at": body["quota"]["next_available_at"]}
    assert body["quota"]["next_available_at"] is not None
    assert "Retry-After" in response.headers


def test_case_i_a_rejected_request_before_reservation_consumes_nothing(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)

    # CV inexistant -> 404, avant toute reservation de quota.
    response = client.post("/api/cv/999999/improve/content", json=_improve_content_payload())
    assert response.status_code == 404
    assert db_session.ai_generation_attempts.count_documents({}) == 0


def test_quota_survives_a_validation_error_without_being_consumed(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    # `options` doit etre une liste : payload invalide -> 422 avant reservation.
    response = client.post("/api/cv/{0}/improve/content".format(cv_id), json={"sections": ["summary"], "options": "not-a-list"})
    assert response.status_code == 422
    assert db_session.ai_generation_attempts.count_documents({}) == 0


# ==========================================================================
# Cas D, E, F - double controle profil + appareil
# ==========================================================================


def test_case_d_profile_maxed_blocks_even_from_a_new_device(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        for _ in range(3):
            assert client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()).status_code == 200

        # Meme profil (cookie d'auth partage), appareil different (cookies
        # separes, meme base) : un TestClient distinct n'a pas de cookie
        # d'authentification -> on copie manuellement celui du premier client
        # pour simuler le meme utilisateur sur un autre appareil.
        other_device_client = _extra_client(db_session)
        other_device_client.cookies.set(settings.AUTH_COOKIE_NAME, client.cookies.get(settings.AUTH_COOKIE_NAME))

        response = other_device_client.post(
            "/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()
        )

    assert response.status_code == 429


def test_case_e_device_maxed_blocks_even_a_new_profile(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        for _ in range(3):
            assert client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()).status_code == 200

        # Meme appareil (memes cookies, y compris le cookie appareil pose sur
        # ce `client`), nouveau profil.
        payload2 = dict(valid_payload)
        payload2["email"] = "autre.personne@example.com"
        client.post("/api/auth/logout")
        _register_and_login(client, payload2)
        cv_id_2 = _create_cv(client)
        _seed(client, cv_id_2)

        response = client.post("/api/cv/{0}/improve/content".format(cv_id_2), json=_improve_content_payload())

    assert response.status_code == 429


def test_case_f_remaining_is_the_more_restrictive_quota(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        # Profil consomme 2 essais depuis deux appareils differents (device
        # A: 1, device B: 1) ; device B recoit un 2e essai d'un autre profil
        # -> device B = 2/3, profil = 2/3 : la 3e action de ce profil sur
        # device B doit annoncer remaining=1 (le plus restrictif).
        assert client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()).status_code == 200

        device_b = _extra_client(db_session)
        device_b.cookies.set(settings.AUTH_COOKIE_NAME, client.cookies.get(settings.AUTH_COOKIE_NAME))
        r = device_b.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())
        assert r.status_code == 200
        device_b_cookie = device_b.cookies.get(settings.DEVICE_COOKIE_NAME)

        other_profile_on_device_b = _extra_client(db_session)
        other_profile_on_device_b.cookies.set(settings.DEVICE_COOKIE_NAME, device_b_cookie)
        other_payload = dict(valid_payload)
        other_payload["email"] = "quelquun.dautre@example.com"
        _register_and_login(other_profile_on_device_b, other_payload)
        other_cv_id = _create_cv(other_profile_on_device_b)
        _seed(other_profile_on_device_b, other_cv_id)
        r2 = other_profile_on_device_b.post(
            "/api/cv/{0}/improve/content".format(other_cv_id), json=_improve_content_payload()
        )
        assert r2.status_code == 200  # device B = 2/3, cet autre profil = 1/3 -> remaining = min(2,1) ? verifie ci-dessous

        # Le profil d'origine, sur device B (2e essai pour lui, 3e pour le device) :
        r3 = device_b.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

    assert r3.status_code == 200
    assert r3.json()["quota"]["remaining"] == 0  # profil=2/3 -> 1 restant, device B=3/3 -> 0 restant -> min=0


# ==========================================================================
# Cas H - concurrence
# ==========================================================================


def test_case_h_concurrent_requests_never_exceed_the_quota(client, valid_payload, db_session):
    import threading

    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        for _ in range(2):
            assert client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload()).status_code == 200

        results = []

        def worker():
            r = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())
            results.append(r.status_code)

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    assert sorted(results) == [200, 429]
    assert db_session.ai_generation_attempts.count_documents({}) == 3


# ==========================================================================
# Cas J - regroupement content+form via X-Generation-Id (un seul clic)
# ==========================================================================


def test_case_j_shared_generation_id_consumes_a_single_attempt(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    generation_id = "shared-click-1"
    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        r1 = client.post(
            "/api/cv/{0}/improve/content".format(cv_id),
            json=_improve_content_payload(),
            headers={"X-Generation-Id": generation_id},
        )
        r2 = client.post(
            "/api/cv/{0}/improve/form".format(cv_id),
            json={"sections": ["summary"], "options": []},
            headers={"X-Generation-Id": generation_id},
        )

    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["quota"]["remaining"] == r2.json()["quota"]["remaining"] == 2
    assert db_session.ai_generation_attempts.count_documents({}) == 1


# ==========================================================================
# Cas G, O - fenetre glissante
# ==========================================================================


def test_case_g_an_attempt_older_than_24h_no_longer_counts(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    me = client.get("/api/auth/me").json()
    old = datetime.now(timezone.utc) - timedelta(hours=25)
    db_session.ai_generation_attempts.insert_one(
        {
            "user_id": me["id"],
            "device_hash": "whatever-not-matched-by-real-cookie",
            "generation_id": "old-one",
            "endpoint": "improve_content",
            "created_at": old,
            "status": "succeeded",
        }
    )

    with patch("app.services.ai.service.improve", return_value=_fake_improve_result()):
        response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

    assert response.status_code == 200
    assert response.json()["quota"]["remaining"] == 2  # l'essai vieux de 25h n'entre pas dans le compte


# ==========================================================================
# Cas M, N - configuration IA et echecs apres reservation
# ==========================================================================


def test_case_m_ai_not_configured_returns_503_without_reserving(client, valid_payload, db_session, monkeypatch):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    monkeypatch.setattr(ai_service, "is_configured", lambda: False)

    response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

    assert response.status_code == 503
    assert db_session.ai_generation_attempts.count_documents({}) == 0


def test_case_n_ai_failure_after_reservation_still_consumes_the_attempt(client, valid_payload, db_session):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    with patch(
        "app.services.ai.service.improve",
        side_effect=ai_service.AIServiceUnavailableError("indisponible"),
    ):
        response = client.post("/api/cv/{0}/improve/content".format(cv_id), json=_improve_content_payload())

    assert response.status_code == 503
    doc = db_session.ai_generation_attempts.find_one({})
    assert doc is not None and doc["status"] == "failed"
