"""Plafond d'inscriptions par appareil et par IP (anti-contournement du quota IA)."""

from typing import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.database import get_db
from app.main import app
from app.services import signup_guard
from tests.conftest import _test_database


@pytest.fixture
def limits(monkeypatch):
    monkeypatch.setattr(settings, "SIGNUP_MAX_PER_DEVICE", 2)
    monkeypatch.setattr(settings, "SIGNUP_MAX_PER_IP", 3)


def _payload(n: int) -> dict:
    return {
        "full_name": "Camille Moreau",
        "email": "user{0}@example.com".format(n),
        "password": "MotDePasse123",
        "password_confirm": "MotDePasse123",
        "accept_terms": True,
    }


def _from_client_ip(asgi_app, host: str):
    """Enveloppe l'app pour que chaque requete semble venir de `host` (TestClient l'impose a "testclient")."""

    async def wrapped(scope, receive, send):
        if scope["type"] == "http":
            scope = {**scope, "client": (host, 50000)}
        await asgi_app(scope, receive, send)

    return wrapped


@pytest.fixture
def ip_client() -> Generator[TestClient, None, None]:
    """Client de test dont la connexion provient d'une IP publique (pas loopback)."""

    def _override_get_db():
        yield _test_database()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(_from_client_ip(app, "203.0.113.7")) as test_client:
        yield test_client
    app.dependency_overrides.clear()


class TestClientIpKey:
    def test_ipv4_is_kept(self):
        assert signup_guard.client_ip_key("203.0.113.7") == "203.0.113.7"

    def test_loopback_and_non_ip_hosts_identify_nobody(self):
        for host in ("127.0.0.1", "::1", "0.0.0.0", "testclient", "", None):
            assert signup_guard.client_ip_key(host) is None

    def test_ipv6_addresses_of_the_same_64_prefix_share_a_key(self):
        a = signup_guard.client_ip_key("2001:db8:1:2:aaaa:bbbb:cccc:dddd")
        b = signup_guard.client_ip_key("2001:db8:1:2:1111:2222:3333:4444")
        other = signup_guard.client_ip_key("2001:db8:1:3::1")
        assert a == b
        assert a != other

    def test_ipv4_mapped_ipv6_is_the_ipv4(self):
        assert signup_guard.client_ip_key("::ffff:203.0.113.7") == "203.0.113.7"


class TestReserve:
    def test_device_limit_refuses_the_extra_signup_and_leaves_no_trace(self, db_session, limits):
        signup_guard.reserve(db_session, "dev-a", None)
        signup_guard.reserve(db_session, "dev-a", None)
        with pytest.raises(signup_guard.SignupLimitReachedError):
            signup_guard.reserve(db_session, "dev-a", None)
        assert db_session.signup_attempts.count_documents({"device_hash": "dev-a"}) == 2
        signup_guard.reserve(db_session, "dev-b", None)

    def test_ip_limit_applies_across_different_devices(self, db_session, limits):
        for device in ("d1", "d2", "d3"):
            signup_guard.reserve(db_session, device, "203.0.113.7")
        with pytest.raises(signup_guard.SignupLimitReachedError):
            signup_guard.reserve(db_session, "d4", "203.0.113.7")
        signup_guard.reserve(db_session, "d4", "203.0.113.8")

    def test_ip_is_stored_hashed_never_in_clear(self, db_session, limits):
        signup_guard.reserve(db_session, "d1", "203.0.113.7")
        stored = db_session.signup_attempts.find_one({})
        assert "203.0.113.7" not in str(stored)
        assert stored["ip_hash"]

    def test_ip_is_neither_counted_nor_stored_while_the_ip_limit_is_off(self, db_session, monkeypatch):
        monkeypatch.setattr(settings, "SIGNUP_MAX_PER_DEVICE", 5)
        monkeypatch.setattr(settings, "SIGNUP_MAX_PER_IP", 0)
        for n in range(4):
            signup_guard.reserve(db_session, "d{0}".format(n), "203.0.113.7")
        assert db_session.signup_attempts.count_documents({"ip_hash": None}) == 4

    def test_the_ip_limit_is_off_by_default_because_the_forwarded_ip_is_forgeable(self):
        assert type(settings).model_fields["SIGNUP_MAX_PER_IP"].default == 0

    def test_loopback_ip_is_never_counted(self, db_session, limits):
        for n in range(10):
            signup_guard.reserve(db_session, "d{0}".format(n), "127.0.0.1")

    def test_release_gives_the_slot_back(self, db_session, limits):
        first = signup_guard.reserve(db_session, "dev-a", None)
        signup_guard.reserve(db_session, "dev-a", None)
        signup_guard.release(db_session, first)
        signup_guard.reserve(db_session, "dev-a", None)

    def test_limits_at_zero_disable_the_guard_entirely(self, db_session, monkeypatch):
        monkeypatch.setattr(settings, "SIGNUP_MAX_PER_DEVICE", 0)
        monkeypatch.setattr(settings, "SIGNUP_MAX_PER_IP", 0)
        for _ in range(20):
            assert signup_guard.reserve(db_session, "dev-a", "203.0.113.7") is None
        assert db_session.signup_attempts.count_documents({}) == 0


class TestRegisterRoute:
    def test_device_limit_blocks_the_extra_account_with_a_readable_429(self, client, limits):
        assert client.post("/api/auth/register", json=_payload(1)).status_code == 201
        assert client.post("/api/auth/register", json=_payload(2)).status_code == 201
        response = client.post("/api/auth/register", json=_payload(3))
        assert response.status_code == 429
        assert response.json()["reason"] == "SIGNUP_LIMIT_REACHED"
        assert "Reessayez plus tard" in response.json()["message"]
        assert _test_database().users.count_documents({"email": "user3@example.com"}) == 0

    def test_a_refused_duplicate_email_does_not_consume_a_slot(self, client, limits):
        assert client.post("/api/auth/register", json=_payload(1)).status_code == 201
        assert client.post("/api/auth/register", json=_payload(1)).status_code == 409
        assert client.post("/api/auth/register", json=_payload(2)).status_code == 201
        assert client.post("/api/auth/register", json=_payload(3)).status_code == 429

    def test_clearing_cookies_defeats_the_device_limit_but_not_the_ip_limit(self, ip_client, limits):
        statuses = []
        for n in range(1, 5):
            ip_client.cookies.clear()
            statuses.append(ip_client.post("/api/auth/register", json=_payload(n)).status_code)
        assert statuses == [201, 201, 201, 429]
