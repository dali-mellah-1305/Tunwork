"""Tests de l'espace administrateur : seed, garde d'acces, profil, liste des utilisateurs."""

from app.core.security import verify_password
from app.models_mongo.user import ADMIN_ROLE, USER_ROLE
from app.services import admin_service

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "admin123"


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _make_admin(db_session, email=ADMIN_EMAIL, password=ADMIN_PASSWORD):
    user, _created = admin_service.ensure_admin_user(db_session, email, password)
    return user


# --------------------------------------------------------------------------
# 1-2. Seed : creation, idempotence, promotion sans ecraser le mot de passe
# --------------------------------------------------------------------------


def test_seed_creates_first_admin(db_session):
    user, created = admin_service.ensure_admin_user(db_session, ADMIN_EMAIL, ADMIN_PASSWORD)

    assert created is True
    assert user.email == ADMIN_EMAIL
    assert user.role == ADMIN_ROLE
    assert user.password_hash != ADMIN_PASSWORD
    assert user.password_hash.startswith("$2b$")
    assert verify_password(ADMIN_PASSWORD, user.password_hash)


def test_seed_is_idempotent(db_session):
    first, first_created = admin_service.ensure_admin_user(db_session, ADMIN_EMAIL, ADMIN_PASSWORD)
    second, second_created = admin_service.ensure_admin_user(db_session, ADMIN_EMAIL, ADMIN_PASSWORD)

    assert first_created is True
    assert second_created is False
    assert first.id == second.id
    assert db_session.users.count_documents({"email": ADMIN_EMAIL}) == 1


def test_seed_promotes_existing_user_without_changing_password(client, db_session):
    payload = {
        "full_name": "Futur Admin",
        "email": ADMIN_EMAIL,
        "password": "MotDePasseOriginal1",
        "password_confirm": "MotDePasseOriginal1",
        "accept_terms": True,
    }
    client.post("/api/auth/register", json=payload)
    original_hash = db_session.users.find_one({"email": ADMIN_EMAIL})["password_hash"]

    user, created = admin_service.ensure_admin_user(db_session, ADMIN_EMAIL, "un-autre-mot-de-passe1")

    assert created is False
    assert user.role == ADMIN_ROLE
    assert user.password_hash == original_hash
    assert verify_password("MotDePasseOriginal1", user.password_hash)


# --------------------------------------------------------------------------
# 3. Authentification de l'administrateur
# --------------------------------------------------------------------------


def test_admin_can_authenticate(client, db_session):
    _make_admin(db_session)

    response = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    assert response.status_code == 200
    assert response.json()["user"]["role"] == ADMIN_ROLE
    assert "tunwork_access_token" in response.cookies


# --------------------------------------------------------------------------
# 4. Acces refuse a un utilisateur standard / anonyme, autorise a un admin
# --------------------------------------------------------------------------

ADMIN_ONLY_ENDPOINTS = [
    "/api/admin/dashboard",
    "/api/admin/dashboard/registrations",
    "/api/admin/profile",
    "/api/admin/users",
    "/api/admin/scraping/status",
]


def test_admin_routes_require_authentication(client):
    for path in ADMIN_ONLY_ENDPOINTS:
        response = client.get(path)
        assert response.status_code == 401, path


def test_admin_routes_reject_standard_user(client, valid_payload):
    _register_and_login(client, valid_payload)

    for path in ADMIN_ONLY_ENDPOINTS:
        response = client.get(path)
        assert response.status_code == 403, path


def test_admin_routes_accept_admin(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    for path in ADMIN_ONLY_ENDPOINTS:
        response = client.get(path)
        assert response.status_code == 200, path


# --------------------------------------------------------------------------
# 5. Dashboard
# --------------------------------------------------------------------------


def test_dashboard_stats_count_users_and_admins(client, db_session, valid_payload):
    _make_admin(db_session)
    client.post("/api/auth/register", json=valid_payload)  # utilisateur standard
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.get("/api/admin/dashboard")

    assert response.status_code == 200
    body = response.json()
    assert body["total_users"] == 2
    assert body["total_admins"] == 1


def test_registrations_series_buckets_by_day_and_fills_gaps(client, db_session):
    from datetime import datetime, timedelta, timezone

    admin_user = _make_admin(db_session)
    today = datetime.now(timezone.utc)

    # Deux inscriptions le meme jour (avant-hier), aucune hier : verifie a la
    # fois le regroupement par date et le remplissage a 0 des jours vides.
    db_session.users.insert_one(
        {
            "_id": 101,
            "full_name": "Ancien 1",
            "email": "ancien1@example.com",
            "password_hash": "x",
            "role": USER_ROLE,
            "is_active": True,
            "created_at": today - timedelta(days=2),
            "updated_at": today - timedelta(days=2),
        }
    )
    db_session.users.insert_one(
        {
            "_id": 102,
            "full_name": "Ancien 2",
            "email": "ancien2@example.com",
            "password_hash": "x",
            "role": USER_ROLE,
            "is_active": True,
            "created_at": today - timedelta(days=2),
            "updated_at": today - timedelta(days=2),
        }
    )

    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    response = client.get("/api/admin/dashboard/registrations", params={"days": 7})

    assert response.status_code == 200
    body = response.json()
    assert body["days"] == 7
    assert len(body["points"]) == 7

    by_date = {point["date"]: point["count"] for point in body["points"]}
    two_days_ago = (today - timedelta(days=2)).date().isoformat()
    yesterday = (today - timedelta(days=1)).date().isoformat()
    admin_created_day = admin_user.created_at.date().isoformat()

    assert by_date[two_days_ago] == 2
    assert by_date[yesterday] == 0
    # L'admin cree par le seed compte lui aussi comme une inscription.
    assert by_date[admin_created_day] >= 1


# --------------------------------------------------------------------------
# 6. Liste des utilisateurs : pagination et recherche
# --------------------------------------------------------------------------


def test_list_users_is_paginated(client, db_session):
    _make_admin(db_session)
    for index in range(5):
        client.post(
            "/api/auth/register",
            json={
                "full_name": "Utilisateur {0}".format(index),
                "email": "user{0}@example.com".format(index),
                "password": "MotDePasse123",
                "password_confirm": "MotDePasse123",
                "accept_terms": True,
            },
        )
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.get("/api/admin/users", params={"page": 1, "page_size": 2})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 6  # 5 standards + l'admin
    assert body["page"] == 1
    assert body["page_size"] == 2
    assert len(body["items"]) == 2


def test_list_users_search_filters_by_name_or_email(client, db_session):
    _make_admin(db_session)
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Camille Moreau",
            "email": "camille@example.com",
            "password": "MotDePasse123",
            "password_confirm": "MotDePasse123",
            "accept_terms": True,
        },
    )
    client.post(
        "/api/auth/register",
        json={
            "full_name": "Nadia Lefevre",
            "email": "nadia@example.com",
            "password": "MotDePasse123",
            "password_confirm": "MotDePasse123",
            "accept_terms": True,
        },
    )
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.get("/api/admin/users", params={"search": "camille"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == "camille@example.com"


# --------------------------------------------------------------------------
# 7. Profil administrateur
# --------------------------------------------------------------------------


def test_admin_can_update_own_full_name_and_email(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.patch(
        "/api/admin/profile", json={"full_name": "Nouvel Admin", "email": "nouvel-admin@gmail.com"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Nouvel Admin"
    assert body["email"] == "nouvel-admin@gmail.com"


def test_admin_can_change_password(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.patch(
        "/api/admin/profile",
        json={"current_password": ADMIN_PASSWORD, "new_password": "NouveauMotDePasse1"},
    )
    assert response.status_code == 200

    client.cookies.clear()
    old_login = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert old_login.status_code == 401

    new_login = client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": "NouveauMotDePasse1"})
    assert new_login.status_code == 200


def test_admin_password_change_requires_correct_current_password(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    response = client.patch(
        "/api/admin/profile",
        json={"current_password": "mauvais-mot-de-passe1", "new_password": "NouveauMotDePasse1"},
    )

    assert response.status_code == 422


# --------------------------------------------------------------------------
# 8. Aucune donnee sensible dans les reponses admin
# --------------------------------------------------------------------------


def test_admin_responses_never_expose_password_hash(client, db_session):
    _make_admin(db_session)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})

    profile_body = client.get("/api/admin/profile").json()
    users_body = client.get("/api/admin/users").json()

    assert "password_hash" not in profile_body
    assert all("password_hash" not in item for item in users_body["items"])
