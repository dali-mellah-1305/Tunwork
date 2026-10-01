from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

import pytest
from app.core.config import settings
from app.services import oauth_service as oauth, email_verification


@pytest.fixture(autouse=True)
def oauth_settings(monkeypatch):
    for provider in ("GOOGLE", "GITHUB"):
        monkeypatch.setattr(settings, provider + "_CLIENT_ID", "test-client")
        monkeypatch.setattr(settings, provider + "_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(settings, "OAUTH_APP_URL", "http://localhost:3000")


HEADERS = {"Origin": "http://localhost:3000"}


def start(client, provider="google", profile="professional", **extra):
    response = client.post("/api/auth/oauth/{0}/start".format(provider),
                           json=dict(profile_type=profile, **extra), headers=HEADERS)
    assert response.status_code == 200, response.text
    params = parse_qs(urlsplit(response.json()["authorization_url"]).query)
    assert params["code_challenge_method"] == ["S256"]
    return params["state"][0]


def identity(provider="google", email="camille@example.com"):
    return {"identity": provider + ":123", "provider": provider, "provider_account_id": "123",
            "email": email, "full_name": "Camille Moreau", "first_name": "Camille", "last_name": "Moreau",
            "avatar_url": "https://example.com/avatar.png", "username": "camille", "profile_url": "https://github.com/camille"}


def callback(client, monkeypatch, provider="google", email="camille@example.com", **extra):
    monkeypatch.setattr(oauth, "exchange", lambda *args: identity(provider, email))
    state = start(client, provider, "student" if provider == "github" else "professional", **extra)
    return client.get("/api/auth/oauth/{0}/callback".format(provider),
                      params={"state": state, "code": "provider-code"}, follow_redirects=False)


def complete(client, **extra):
    return client.post("/api/auth/oauth/complete", json=dict(full_name="Camille Moreau", accept_terms=True, **extra), headers=HEADERS)


@pytest.mark.parametrize("provider", ["google", "github"])
def test_create_reconnect_persist_and_no_tokens(client, db_session, monkeypatch, provider):
    result = callback(client, monkeypatch, provider)
    assert result.headers["location"].endswith("/oauth/complete")
    assert db_session.users.count_documents({}) == 0
    response = complete(client)
    assert response.status_code == 200, response.text
    assert response.json()["redirect_url"] == "/dashboard"
    assert "HttpOnly" in response.headers["set-cookie"]
    user = client.get("/api/auth/me").json()
    assert user["profile_type"] == ("student" if provider == "github" else "professional")
    assert user["role"] == "USER"
    doc = db_session.users.find_one()
    assert doc["oauth_accounts"][0]["provider_account_id"] == "123"
    assert doc["password_hash"] == ""
    assert "access_token" not in str(doc) and "refresh_token" not in str(doc)
    client.post("/api/auth/logout")
    response = callback(client, monkeypatch, provider)
    assert response.headers["location"] == "http://localhost:3000/dashboard"
    assert client.get("/api/auth/me").json()["id"] == user["id"]
    assert db_session.users.count_documents({}) == 1


def test_same_email_requires_explicit_link(client, db_session, valid_payload, monkeypatch):
    client.post("/api/auth/register", json=valid_payload)
    callback(client, monkeypatch)
    assert client.get("/api/auth/oauth/pending").json()["needs_link"] is True
    assert complete(client, password="incorrect").status_code == 403
    assert not db_session.users.find_one().get("oauth_accounts")
    assert complete(client, password=valid_payload["password"]).status_code == 200
    assert len(db_session.users.find_one()["oauth_accounts"]) == 1
    assert db_session.users.count_documents({}) == 1
    assert complete(client).status_code == 400


def test_multiple_providers_same_student(client, db_session, valid_payload, monkeypatch):
    client.post("/api/auth/register", json=dict(valid_payload, profile_type="student"))
    callback(client, monkeypatch)
    assert complete(client, password=valid_payload["password"]).status_code == 200
    callback(client, monkeypatch, "github")
    assert complete(client).status_code == 200  # session existante, toujours un consentement explicite
    assert len(db_session.users.find_one()["oauth_accounts"]) == 2
    assert db_session.users.count_documents({}) == 1


def test_github_denied_at_start_and_callback_for_existing_nonstudent(client, db_session, valid_payload, monkeypatch):
    assert client.post("/api/auth/oauth/github/start", json={"profile_type": "professional"}, headers=HEADERS).status_code == 403
    client.post("/api/auth/register", json=valid_payload)
    result = callback(client, monkeypatch, "github")  # le client prétend être étudiant
    assert "oauth_error=" in result.headers["location"]
    assert db_session.users.find_one().get("profile_type") == "professional"
    assert not db_session.users.find_one().get("oauth_accounts")


def test_github_reconnect_rechecks_persisted_profile(client, db_session, monkeypatch):
    callback(client, monkeypatch, "github")
    complete(client)
    db_session.users.update_one({}, {"$set": {"profile_type": "professional"}})
    client.post("/api/auth/logout")
    result = callback(client, monkeypatch, "github")
    assert "oauth_error=" in result.headers["location"]
    assert client.get("/api/auth/me").status_code == 401


def test_invalid_expired_replayed_cross_browser_state_and_cancel(client, db_session, monkeypatch):
    calls = []
    monkeypatch.setattr(oauth, "exchange", lambda *args: calls.append(args))
    state = start(client)
    browser = client.cookies.get("tunwork_oauth_browser")
    client.cookies.clear()
    assert "oauth_error=" in client.get("/api/auth/oauth/google/callback", params={"state": state, "code": "x"}, follow_redirects=False).headers["location"]
    client.cookies.set("tunwork_oauth_browser", browser)
    response = client.get("/api/auth/oauth/google/callback", params={"state": state, "error": "access_denied"}, follow_redirects=False)
    assert "oauth_error=" in response.headers["location"]
    assert "oauth_error=" in client.get("/api/auth/oauth/google/callback", params={"state": state, "code": "x"}, follow_redirects=False).headers["location"]
    state = start(client)
    db_session.oauth_flows.update_many({}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}})
    assert "oauth_error=" in client.get("/api/auth/oauth/google/callback", params={"state": state, "code": "x"}, follow_redirects=False).headers["location"]
    assert calls == []


def test_missing_email_must_be_verified(client, db_session, monkeypatch):
    sent = []
    monkeypatch.setattr(email_verification, "send_code", lambda email, code: sent.append((email, code)))
    callback(client, monkeypatch, "github", email=None)
    assert complete(client).status_code == 400
    assert db_session.users.count_documents({}) == 0
    assert client.post("/api/auth/oauth/email/request", json={"email": "verified@example.com"}, headers=HEADERS).status_code == 200
    assert client.post("/api/auth/oauth/email/confirm", json={"email": "other@example.com", "code": sent[0][1]}, headers=HEADERS).status_code == 400
    payload = {"email": "verified@example.com", "code": sent[0][1]}
    assert client.post("/api/auth/oauth/email/confirm", json=payload, headers=HEADERS).status_code == 200
    assert complete(client).status_code == 200
    assert db_session.users.find_one()["email"] == "verified@example.com"


def test_disabled_account_refused(client, db_session, monkeypatch):
    callback(client, monkeypatch)
    complete(client)
    db_session.users.update_one({}, {"$set": {"is_active": False}})
    client.post("/api/auth/logout")
    assert "oauth_error=" in callback(client, monkeypatch).headers["location"]
    assert client.get("/api/auth/me").status_code == 401


def test_origin_and_return_url_and_terms(client, monkeypatch):
    assert client.post("/api/auth/oauth/google/start", json={}, headers={"Origin": "https://attacker.example"}).status_code == 403
    callback(client, monkeypatch, next="https://attacker.example")
    assert client.post("/api/auth/oauth/complete", json={"full_name": "Camille"}, headers=HEADERS).status_code == 422
    assert complete(client).json()["redirect_url"] == "/dashboard"


def test_configuration_exposes_no_secrets(client, monkeypatch):
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "")
    assert client.get("/api/auth/oauth/providers").json() == {"google": False, "github": True}
    assert client.post("/api/auth/oauth/google/start", json={}, headers=HEADERS).status_code == 503


def test_legacy_reset_cannot_take_over_oauth_account(client, monkeypatch):
    callback(client, monkeypatch)
    complete(client)
    result = client.post("/api/auth/forgot-password", json={"email": "camille@example.com", "new_password": "Attack123", "new_password_confirm": "Attack123"})
    assert result.status_code == 422


def test_oauth_only_account_can_link_using_another_tab(client, db_session, monkeypatch):
    callback(client, monkeypatch, "github")
    assert complete(client).status_code == 200
    client.post("/api/auth/logout")
    callback(client, monkeypatch, "google")
    pending_cookie = client.cookies.get("tunwork_oauth_pending")
    # La connexion connue dans un autre onglet ne doit pas perdre la liaison.
    assert callback(client, monkeypatch, "github").headers["location"].endswith("/dashboard")
    assert client.cookies.get("tunwork_oauth_pending") == pending_cookie
    assert complete(client).status_code == 200
    assert len(db_session.users.find_one()["oauth_accounts"]) == 2


def test_payment_return_is_preserved_and_signup_guard_applies(client, monkeypatch, db_session):
    monkeypatch.setattr(settings, "SIGNUP_MAX_PER_DEVICE", 1)
    target = "/payment/checkout?plan=12345678-1234-1234-1234-123456789abc"
    callback(client, monkeypatch, next=target)
    assert complete(client).json()["redirect_url"] == target
    client.post("/api/auth/logout")
    # Une autre identité sur le même appareil doit respecter la limite classique.
    monkeypatch.setattr(oauth, "exchange", lambda *args: dict(identity(email="second@example.com"), identity="google:456", provider_account_id="456"))
    state = start(client)
    client.get("/api/auth/oauth/google/callback", params={"state": state, "code": "code"}, follow_redirects=False)
    assert complete(client).status_code == 429
    assert db_session.users.count_documents({}) == 1
