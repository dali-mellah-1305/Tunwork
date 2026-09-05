"""Tests du repli navigateur (voir plan_scraping.md section 4).

Jamais de vrai Chromium ici : `FallbackFetcher` accepte un `http_fetcher` et
un `browser_fetcher` injectes, tous deux de simples `FakeFetcher`.
"""

import pytest

from app.services.scraping.browser import FallbackFetcher
from app.services.scraping.errors import SourceBlockedError
from tests.scraping_helpers import FakeFetcher


def test_fallback_disabled_never_touches_browser():
    http_fetcher = FakeFetcher({"https://example.com/x": SourceBlockedError("bloque")})
    browser_fetcher = FakeFetcher({})  # ne devrait jamais etre appele

    fetcher = FallbackFetcher(http_fetcher=http_fetcher, browser_fetcher=browser_fetcher, enabled=False)

    with pytest.raises(SourceBlockedError):
        fetcher.get("https://example.com/x")
    assert browser_fetcher.requested_urls == []


def test_fallback_enabled_uses_browser_after_http_block():
    http_fetcher = FakeFetcher({"https://example.com/x": SourceBlockedError("bloque")})
    browser_fetcher = FakeFetcher({"https://example.com/x": (200, "<html>ok</html>")})

    fetcher = FallbackFetcher(http_fetcher=http_fetcher, browser_fetcher=browser_fetcher, enabled=True)
    result = fetcher.get("https://example.com/x")

    assert result.status_code == 200
    assert result.text == "<html>ok</html>"
    assert browser_fetcher.requested_urls == ["https://example.com/x"]


def test_fallback_enabled_still_raises_if_browser_also_blocked():
    http_fetcher = FakeFetcher({"https://example.com/x": SourceBlockedError("bloque http")})
    browser_fetcher = FakeFetcher({"https://example.com/x": SourceBlockedError("bloque navigateur aussi")})

    fetcher = FallbackFetcher(http_fetcher=http_fetcher, browser_fetcher=browser_fetcher, enabled=True)

    with pytest.raises(SourceBlockedError):
        fetcher.get("https://example.com/x")


def test_fallback_does_not_engage_on_non_blocking_errors():
    """Une simple panne reseau (deja retentee par HttpFetcher) ne doit pas escalader au navigateur."""
    from app.services.scraping.errors import NetworkError

    http_fetcher = FakeFetcher({"https://example.com/x": NetworkError("panne")})
    browser_fetcher = FakeFetcher({})

    fetcher = FallbackFetcher(http_fetcher=http_fetcher, browser_fetcher=browser_fetcher, enabled=True)

    with pytest.raises(NetworkError):
        fetcher.get("https://example.com/x")
    assert browser_fetcher.requested_urls == []
