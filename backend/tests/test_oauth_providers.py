import json
import time
from urllib.parse import parse_qs

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from app.core.config import settings
from app.services import oauth_service as oauth


@pytest.fixture
def credentials(monkeypatch):
    for prefix in ("GOOGLE", "GITHUB"):
        monkeypatch.setattr(settings, prefix + "_CLIENT_ID", "client")
        monkeypatch.setattr(settings, prefix + "_CLIENT_SECRET", "secret")
    return {"nonce": "nonce", "verifier": "verifier"}


def mock_http(monkeypatch, handler):
    factory = httpx.Client
    monkeypatch.setattr(oauth.httpx, "Client", lambda **kwargs: factory(transport=httpx.MockTransport(handler), **kwargs))


@pytest.mark.parametrize("invalid", [None, "nonce", "aud", "iss", "exp", "signature"])
def test_google_signature_claims_and_pkce(monkeypatch, credentials, invalid):
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private.public_key()))
    jwk["kid"] = "key"
    claims = {"iss": "https://accounts.google.com", "aud": "client", "exp": int(time.time()) + 300,
              "iat": int(time.time()), "nonce": "nonce", "sub": "google-123",
              "email": "person@example.com", "email_verified": True, "given_name": "Camille", "family_name": "Moreau"}
    if invalid in ("nonce", "aud", "iss"):
        claims[invalid] = "wrong"
    if invalid == "exp":
        claims["exp"] = int(time.time()) - 60
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048) if invalid == "signature" else private
    token = jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "key"})

    def handler(request):
        if request.url.path == "/token":
            body = parse_qs(request.content.decode())
            assert body["code_verifier"] == ["verifier"]
            assert body["client_secret"] == ["secret"]
            return httpx.Response(200, json={"id_token": token, "access_token": "not-stored"})
        return httpx.Response(200, json={"keys": [jwk]})
    mock_http(monkeypatch, handler)
    if invalid:
        with pytest.raises(HTTPException):
            oauth.exchange("google", "code", credentials)
    else:
        identity = oauth.exchange("google", "code", credentials)
        assert identity["provider_account_id"] == "google-123"
        assert identity["email"] == "person@example.com"
        assert identity["first_name"] == "Camille"


@pytest.mark.parametrize("emails, expected", [
    ([{"email": "private@example.com", "verified": True, "primary": True}], "private@example.com"),
    ([{"email": "unverified@example.com", "verified": False, "primary": True}], None),
    ([], None),
])
def test_github_private_email_requires_verified_email(monkeypatch, credentials, emails, expected):
    def handler(request):
        if request.url.path.endswith("access_token"):
            assert parse_qs(request.content.decode())["code_verifier"] == ["verifier"]
            return httpx.Response(200, json={"access_token": "provider-secret"})
        assert request.headers["Authorization"] == "Bearer provider-secret"
        if request.url.path == "/user/emails":
            return httpx.Response(200, json=emails)
        return httpx.Response(200, json={"id": 42, "login": "student", "email": "ignored@example.com", "name": None})
    mock_http(monkeypatch, handler)
    identity = oauth.exchange("github", "code", credentials)
    assert identity["provider_account_id"] == "42"
    assert identity["email"] == expected
    assert "access_token" not in identity


def test_provider_failure_is_safe(monkeypatch, credentials):
    mock_http(monkeypatch, lambda request: httpx.Response(500, text="sensitive upstream body"))
    with pytest.raises(HTTPException) as exc:
        oauth.exchange("github", "code", credentials)
    assert exc.value.status_code == 502
    assert "sensitive" not in exc.value.detail
