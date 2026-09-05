"""Repli navigateur (Playwright) pour une source bloquee en HTTP simple.

Desactive par defaut (`SCRAPING_BROWSER_FETCH_ENABLED=false`) : cout memoire
non negligeable sur cette machine (voir dev_environment_memory_constraints),
et n'aide que pour certains challenges anti-bot "managed" qui laissent
parfois passer un vrai navigateur executant son JavaScript sans interaction
humaine. Navigation strictement normale : pas de plugin stealth, pas de
spoofing d'empreinte, pas de solveur de CAPTCHA (voir plan_scraping.md
section 4 - aucun contournement de protection). Si le challenge persiste
malgre le navigateur, le comportement est identique a l'echec HTTP :
`SourceBlockedError`, run `failed`, notification admin.

Playwright est deja une dependance du backend (export CV, voir
`app/services/cv_export_service.py`) : aucune dependance supplementaire.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

from playwright.sync_api import Browser, Playwright, TimeoutError as PlaywrightTimeoutError, sync_playwright

from app.core.config import settings
from app.services.scraping.errors import NetworkError, ScrapingTimeoutError, SourceBlockedError
from app.services.scraping.http import FetchResult, HttpFetcher, is_challenge_response

logger = logging.getLogger("tunwork.scraping")


class BrowserFetcher:
    """Meme interface que `HttpFetcher.get()`, execution via un Chromium headless."""

    def __init__(self, user_agent: Optional[str] = None, timeout_seconds: Optional[float] = None) -> None:
        self._user_agent = user_agent or settings.SCRAPING_USER_AGENT
        self._timeout_ms = (timeout_seconds or settings.SCRAPING_REQUEST_TIMEOUT_SECONDS) * 1000
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None

    def _ensure_browser(self) -> Browser:
        if self._browser is None:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch()
        return self._browser

    def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> FetchResult:
        browser = self._ensure_browser()
        context = browser.new_context(user_agent=self._user_agent, extra_http_headers=headers or {})
        page = context.new_page()
        try:
            response = page.goto(url, timeout=self._timeout_ms, wait_until="domcontentloaded")
            if response is None:
                raise NetworkError(f"Navigation impossible vers {url}")
            status_code = response.status
            response_headers = dict(response.headers)
            # Laisse une chance a un challenge JS de se resoudre de lui-meme
            # (redirection automatique post-verification), sans interaction.
            page.wait_for_timeout(3000)
            html = page.content()
            final_url = page.url
        except PlaywrightTimeoutError as exc:
            raise ScrapingTimeoutError(f"Timeout navigateur sur {url}") from exc
        finally:
            context.close()

        if is_challenge_response(status_code, response_headers, html):
            raise SourceBlockedError(
                f"Source protegee par un challenge anti-bot, meme via navigateur : {url}"
            )

        return FetchResult(url=url, status_code=status_code, text=html, final_url=final_url)

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None

    def __enter__(self) -> "BrowserFetcher":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


class FallbackFetcher:
    """HTTP d'abord, repli navigateur seulement si `SCRAPING_BROWSER_FETCH_ENABLED`
    et uniquement sur `SourceBlockedError` (jamais sur une simple panne reseau,
    ou le retry/backoff de `HttpFetcher` a deja fait son travail).

    `browser_fetcher`/`enabled` sont injectables pour les tests, afin de ne
    jamais avoir a lancer un vrai Chromium dans la suite de tests.
    """

    def __init__(
        self,
        http_fetcher: Optional[HttpFetcher] = None,
        browser_fetcher: Optional[Any] = None,
        browser_fetcher_factory: Optional[Callable[[], Any]] = None,
        enabled: Optional[bool] = None,
    ) -> None:
        self._http = http_fetcher or HttpFetcher()
        self._browser = browser_fetcher
        self._browser_fetcher_factory = browser_fetcher_factory or BrowserFetcher
        self._enabled = settings.SCRAPING_BROWSER_FETCH_ENABLED if enabled is None else enabled

    def _browser_instance(self) -> Any:
        if self._browser is None:
            self._browser = self._browser_fetcher_factory()
        return self._browser

    def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> FetchResult:
        try:
            return self._http.get(url, headers=headers)
        except SourceBlockedError:
            if not self._enabled:
                raise
            logger.info("scraping.fetch.browser_fallback url=%s", url)
            return self._browser_instance().get(url, headers=headers)

    def close(self) -> None:
        self._http.close()
        if self._browser is not None:
            self._browser.close()

    def __enter__(self) -> "FallbackFetcher":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()
