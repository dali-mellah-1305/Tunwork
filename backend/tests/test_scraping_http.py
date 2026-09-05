"""Tests directs de `HttpFetcher` (retry/backoff/detection de challenge).

Comble un vide signale par l'audit (`scraping_audit_report.md`, section 7,
MEDIUM) : jusqu'ici seul `FakeFetcher` (un simple double de test) etait
exerce ; la logique reelle de `HttpFetcher` n'etait jamais executee.

`httpx.MockTransport` remplace le reseau : aucun test ici ne contacte un
serveur reel. `time.sleep` est neutralise pour que les tests de backoff
(qui attendraient sinon plusieurs secondes reelles) restent rapides.
"""

import httpx
import pytest

from app.services.scraping import http as http_module
from app.services.scraping.errors import (
    NetworkError,
    ScrapingTimeoutError,
    SourceBlockedError,
    SourceUnavailableError,
)
from app.services.scraping.http import HttpFetcher, is_challenge_response


def _fetcher_with_transport(handler, **kwargs):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    kwargs.setdefault("delay_seconds", 0)
    return HttpFetcher(client=client, **kwargs)


# ---------------------------------------------------------------------------
# is_challenge_response : fonction pure, testee independamment du client HTTP.
# ---------------------------------------------------------------------------


def test_is_challenge_response_detects_cloudflare_header():
    assert is_challenge_response(403, {"cf-mitigated": "challenge"}, "") is True


def test_is_challenge_response_detects_body_signature():
    assert is_challenge_response(403, {}, "<title>Just a moment...</title>") is True
    assert is_challenge_response(503, {}, "window._cf_chl_opt = {}") is True


def test_is_challenge_response_false_for_ordinary_403():
    assert is_challenge_response(403, {}, "<h1>Forbidden</h1>") is False


def test_is_challenge_response_false_for_unrelated_status():
    assert is_challenge_response(200, {"cf-mitigated": "challenge"}, "") is False


# ---------------------------------------------------------------------------
# HttpFetcher.get() : succes, retry/backoff, blocage, erreurs reseau.
# ---------------------------------------------------------------------------


def test_get_succeeds_on_first_try():
    def handler(_request):
        return httpx.Response(200, text="<html>ok</html>")

    fetcher = _fetcher_with_transport(handler, max_retries=3)
    result = fetcher.get("https://example.com/")

    assert result.status_code == 200
    assert result.text == "<html>ok</html>"


def test_get_retries_on_server_error_then_succeeds(monkeypatch):
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)
    attempts = {"count": 0}

    def handler(_request):
        attempts["count"] += 1
        if attempts["count"] < 3:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, text="ok")

    fetcher = _fetcher_with_transport(handler, max_retries=3)
    result = fetcher.get("https://example.com/")

    assert result.status_code == 200
    assert attempts["count"] == 3


def test_get_raises_after_exhausting_retries(monkeypatch):
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)
    attempts = {"count": 0}

    def handler(_request):
        attempts["count"] += 1
        return httpx.Response(503, text="unavailable")

    fetcher = _fetcher_with_transport(handler, max_retries=2)
    with pytest.raises(SourceUnavailableError):
        fetcher.get("https://example.com/")

    assert attempts["count"] == 3  # tentative initiale + 2 retries, jamais plus


def test_get_raises_source_blocked_without_any_retry(monkeypatch):
    """Un challenge anti-bot ne doit jamais etre retente (plan_scraping.md section 4)."""
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)
    attempts = {"count": 0}

    def handler(_request):
        attempts["count"] += 1
        return httpx.Response(403, headers={"cf-mitigated": "challenge"}, text="Just a moment...")

    fetcher = _fetcher_with_transport(handler, max_retries=3)
    with pytest.raises(SourceBlockedError):
        fetcher.get("https://example.com/")

    assert attempts["count"] == 1


def test_get_respects_retry_after_header_on_429(monkeypatch):
    sleep_calls = []
    monkeypatch.setattr(http_module.time, "sleep", lambda s: sleep_calls.append(s))
    attempts = {"count": 0}

    def handler(_request):
        attempts["count"] += 1
        if attempts["count"] == 1:
            return httpx.Response(429, headers={"retry-after": "5"}, text="slow down")
        return httpx.Response(200, text="ok")

    fetcher = _fetcher_with_transport(handler, max_retries=2)
    result = fetcher.get("https://example.com/")

    assert result.status_code == 200
    assert any(wait >= 5 for wait in sleep_calls)


def test_get_raises_network_error_on_connection_failure(monkeypatch):
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)

    def handler(request):
        raise httpx.ConnectError("refused", request=request)

    fetcher = _fetcher_with_transport(handler, max_retries=1)
    with pytest.raises(NetworkError):
        fetcher.get("https://example.com/")


def test_get_raises_timeout_error_on_timeout(monkeypatch):
    monkeypatch.setattr(http_module.time, "sleep", lambda _s: None)

    def handler(request):
        raise httpx.ConnectTimeout("timed out", request=request)

    fetcher = _fetcher_with_transport(handler, max_retries=1)
    with pytest.raises(ScrapingTimeoutError):
        fetcher.get("https://example.com/")


def test_get_does_not_retry_on_404():
    attempts = {"count": 0}

    def handler(_request):
        attempts["count"] += 1
        return httpx.Response(404, text="not found")

    fetcher = _fetcher_with_transport(handler, max_retries=3)
    result = fetcher.get("https://example.com/missing")

    assert result.status_code == 404
    assert attempts["count"] == 1  # une 404 n'est jamais une panne transitoire
