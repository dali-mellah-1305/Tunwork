"""Tests d'integration des routes d'authentification."""

from app.core.config import settings


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


# --------------------------------------------------------------------------
# Inscription
# --------------------------------------------------------------------------


def test_register_creates_user(client, valid_payload, db_session):
    response = client.post("/api/auth/register", json=valid_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "camille@example.com"
    assert body["full_name"] == "Camille Moreau"
    assert body["is_active"] is True
    # Aucune donnee sensible ne doit sortir de l'API.
    assert "password" not in body
    assert "password_hash" not in body

    user = db_session.users.find_one({"email": "camille@example.com"})
    assert user["password_hash"] != valid_payload["password"]
    assert user["password_hash"].startswith("$2b$")


def test_register_normalizes_email_and_name(client, valid_payload):
    payload = dict(valid_payload, email="  CAMILLE@Example.COM ", full_name="  Camille   Moreau ")
    response = client.post("/api/auth/register", json=payload)

    assert response.status_code == 201
    assert response.json()["email"] == "camille@example.com"
    assert response.json()["full_name"] == "Camille Moreau"


def test_register_duplicate_email_returns_409(client, valid_payload):
    assert client.post("/api/auth/register", json=valid_payload).status_code == 201

    response = client.post("/api/auth/register", json=dict(valid_payload, full_name="Autre Nom"))

    assert response.status_code == 409
    assert "deja utilisee" in response.json()["message"]


def test_register_duplicate_email_is_case_insensitive(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post("/api/auth/register", json=dict(valid_payload, email="CAMILLE@EXAMPLE.COM"))

    assert response.status_code == 409


def test_register_invalid_email_returns_422(client, valid_payload):
    response = client.post("/api/auth/register", json=dict(valid_payload, email="pas-un-email"))

    assert response.status_code == 422
    assert "email" in response.json()["errors"]


def test_register_weak_password_returns_422(client, valid_payload):
    response = client.post(
        "/api/auth/register",
        json=dict(valid_payload, password="court", password_confirm="court"),
    )

    assert response.status_code == 422
    assert "password" in response.json()["errors"]


def test_register_password_without_digit_returns_422(client, valid_payload):
    response = client.post(
        "/api/auth/register",
        json=dict(valid_payload, password="MotDePasse", password_confirm="MotDePasse"),
    )

    assert response.status_code == 422
    assert "chiffre" in response.json()["errors"]["password"]


def test_register_password_mismatch_returns_422(client, valid_payload):
    response = client.post(
        "/api/auth/register",
        json=dict(valid_payload, password_confirm="AutreMotDePasse123"),
    )

    assert response.status_code == 422
    assert "correspondent pas" in response.json()["message"]


def test_register_without_accepting_terms_returns_422(client, valid_payload):
    response = client.post("/api/auth/register", json=dict(valid_payload, accept_terms=False))

    assert response.status_code == 422
    assert "accept_terms" in response.json()["errors"]


def test_register_short_name_returns_422(client, valid_payload):
    response = client.post("/api/auth/register", json=dict(valid_payload, full_name="A"))

    assert response.status_code == 422
    assert "full_name" in response.json()["errors"]


# --------------------------------------------------------------------------
# Connexion
# --------------------------------------------------------------------------


def test_login_success_sets_cookie(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"]["email"] == "camille@example.com"
    assert body["access_token"]
    assert "password_hash" not in body["user"]

    cookie = response.cookies.get(settings.AUTH_COOKIE_NAME)
    assert cookie
    assert "httponly" in response.headers["set-cookie"].lower()


def test_login_is_case_insensitive_on_email(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post(
        "/api/auth/login",
        json={"email": "CAMILLE@EXAMPLE.COM", "password": valid_payload["password"]},
    )

    assert response.status_code == 200


def test_login_wrong_password_returns_401(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": "MauvaisMotDePasse1"},
    )

    assert response.status_code == 401
    assert response.json()["message"] == "Email ou mot de passe incorrect."


def test_login_unknown_user_returns_401_with_same_message(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "inconnu@example.com", "password": "MotDePasse123"},
    )

    assert response.status_code == 401
    # Message identique au mauvais mot de passe : pas d'enumeration de comptes.
    assert response.json()["message"] == "Email ou mot de passe incorrect."


def test_login_inactive_user_returns_403(client, valid_payload, db_session):
    client.post("/api/auth/register", json=valid_payload)
    db_session.users.update_one({"email": valid_payload["email"]}, {"$set": {"is_active": False}})

    response = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    assert response.status_code == 403


# --------------------------------------------------------------------------
# Mot de passe oublie
# --------------------------------------------------------------------------


def test_forgot_password_resets_and_allows_relogin(client, valid_payload, monkeypatch):
    from app.services import email_verification
    sent = []
    monkeypatch.setattr(email_verification, "send_code", lambda email, code: sent.append(code))
    client.post("/api/auth/register", json=valid_payload)
    headers = {"Origin": settings.OAUTH_APP_URL}
    assert client.post("/api/auth/forgot-password/request", json={"email": valid_payload["email"]}, headers=headers).status_code == 200

    response = client.post(
        "/api/auth/forgot-password",
        headers=headers,
        json={
            "verification_code": sent[0],
            "email": valid_payload["email"],
            "new_password": "NouveauMdp123",
            "new_password_confirm": "NouveauMdp123",
        },
    )
    assert response.status_code == 200

    old_password_login = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )
    assert old_password_login.status_code == 401

    new_password_login = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": "NouveauMdp123"},
    )
    assert new_password_login.status_code == 200


def test_forgot_password_without_proof_is_rejected(client):
    response = client.post(
        "/api/auth/forgot-password",
        json={
            "email": "inconnu@example.com",
            "new_password": "NouveauMdp123",
            "new_password_confirm": "NouveauMdp123",
        },
    )

    assert response.status_code == 422


def test_forgot_password_mismatch_returns_422(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post(
        "/api/auth/forgot-password",
        json={
            "verification_code": "000000",
            "email": valid_payload["email"],
            "new_password": "NouveauMdp123",
            "new_password_confirm": "AutreMdp123",
        },
    )

    assert response.status_code == 422
    assert "correspondent pas" in response.json()["message"]


def test_forgot_password_weak_password_returns_422(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)

    response = client.post(
        "/api/auth/forgot-password",
        json={
            "email": valid_payload["email"],
            "new_password": "court",
            "new_password_confirm": "court",
        },
    )

    assert response.status_code == 422
    assert "new_password" in response.json()["errors"]


# --------------------------------------------------------------------------
# Session / deconnexion
# --------------------------------------------------------------------------


def test_me_requires_authentication(client):
    response = client.get("/api/auth/me")

    assert response.status_code == 401
    assert "message" in response.json()


def test_me_returns_current_user_with_cookie(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == "camille@example.com"
    assert "password_hash" not in response.json()


def test_me_accepts_bearer_token(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    token = client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    ).json()["access_token"]
    client.cookies.clear()

    response = client.get("/api/auth/me", headers={"Authorization": "Bearer " + token})

    assert response.status_code == 200


def test_me_rejects_invalid_token(client):
    client.cookies.set(settings.AUTH_COOKIE_NAME, "jeton-invalide")

    response = client.get("/api/auth/me")

    assert response.status_code == 401


def test_update_me_requires_authentication(client):
    response = client.patch("/api/auth/me", json={"full_name": "Nouveau Nom"})

    assert response.status_code == 401


def test_update_me_changes_full_name_and_email(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    response = client.patch(
        "/api/auth/me", json={"full_name": "Camille Dupont", "email": "camille.dupont@example.com"}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["full_name"] == "Camille Dupont"
    assert body["email"] == "camille.dupont@example.com"
    # La session reste valide avec le nouvel email : pas besoin de se reconnecter.
    assert client.get("/api/auth/me").json()["email"] == "camille.dupont@example.com"


def test_update_me_rejects_email_already_used_by_another_account(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    other_payload = dict(valid_payload, email="autre@example.com", full_name="Autre Personne")
    client.post("/api/auth/register", json=other_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    response = client.patch("/api/auth/me", json={"email": "autre@example.com"})

    assert response.status_code == 409


def test_update_me_changes_password_with_correct_current_password(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    response = client.patch(
        "/api/auth/me",
        json={"current_password": valid_payload["password"], "new_password": "NouveauMdp123"},
    )
    assert response.status_code == 200

    client.post("/api/auth/logout")
    relogin = client.post(
        "/api/auth/login", json={"email": valid_payload["email"], "password": "NouveauMdp123"}
    )
    assert relogin.status_code == 200


def test_update_me_rejects_password_change_with_wrong_current_password(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )

    response = client.patch(
        "/api/auth/me",
        json={"current_password": "mauvais-mot-de-passe", "new_password": "NouveauMdp123"},
    )

    assert response.status_code == 422


def test_logout_clears_session(client, valid_payload):
    client.post("/api/auth/register", json=valid_payload)
    client.post(
        "/api/auth/login",
        json={"email": valid_payload["email"], "password": valid_payload["password"]},
    )
    assert client.get("/api/auth/me").status_code == 200

    response = client.post("/api/auth/logout")

    assert response.status_code == 200
    assert client.get("/api/auth/me").status_code == 401
