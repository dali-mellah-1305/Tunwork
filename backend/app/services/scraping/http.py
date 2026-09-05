"""Client HTTP du scraping : httpx synchrone, cadence, retry/backoff, detection de blocage.

Reprend le style deja utilise pour l'OCR (`app/services/ocr_service.py`) :
`httpx.Client` partage, thread-safe, ferme explicitement. Contrairement a
l'OCR (un seul service interne de confiance), ce client parle a des sites
tiers : il applique donc en plus une cadence entre requetes (politesse) et
distingue un blocage explicite (jamais retente, voir errors.SourceBlockedError)
d'une panne transitoire (retentee avec backoff).
"""

from __future__ import annotations

import logging
import random
import threading
import time
from dataclasses import dataclass
from typing import Dict, Optional

import httpx

from app.core.config import settings
from app.services.scraping.errors import (
    NetworkError,
    RateLimitError,
    ScrapingTimeoutError,
    SourceUnavailableError,
)

logger = logging.getLogger("tunwork.scraping")

_RETRYABLE_STATUS = {500, 502, 503, 504}


@dataclass
class FetchResult:
    url: str
    status_code: int
    text: str
    final_url: str


def is_challenge_response(status_code: int, headers: Dict[str, str], text: str) -> bool:
    """Detecte un challenge anti-bot managed (Cloudflare) sans tenter de le franchir.

    Verifie a la fois l'en-tete dedie (present sur les reponses recentes de
    Cloudflare) et une signature stable dans le corps, pour rester robuste si
    l'un des deux disparait. Fonction pure (pas de dependance a httpx) afin
    d'etre reutilisable par `browser.py` (reponse Playwright).
    """
    if status_code not in (403, 503):
        return False
    if (headers.get("cf-mitigated") or "").lower() == "challenge":
        return True
    snippet = text[:4096] if text else ""
    return "_cf_chl_opt" in snippet or "Just a moment" in snippet


def _looks_like_challenge(response: httpx.Response) -> bool:
    return is_challenge_response(response.status_code, dict(response.headers), response.text or "")


class HttpFetcher:
    """Recupere des pages HTML avec cadence, retry et detection de blocage.

    Une instance est creee par run de scraping (pas de partage entre runs) :
    le throttling est donc naturellement scope au run en cours.
    """

    def __init__(
        self,
        user_agent: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        delay_seconds: Optional[float] = None,
        max_concurrency: Optional[int] = None,
        client: Optional[httpx.Client] = None,
    ) -> None:
        self._user_agent = user_agent or settings.SCRAPING_USER_AGENT
        self._timeout = timeout_seconds or settings.SCRAPING_REQUEST_TIMEOUT_SECONDS
        self._max_retries = max_retries if max_retries is not None else settings.SCRAPING_MAX_RETRIES
        self._delay_seconds = delay_seconds if delay_seconds is not None else settings.SCRAPING_DELAY_SECONDS
        self._semaphore = threading.BoundedSemaphore(
            max(1, max_concurrency or settings.SCRAPING_MAX_CONCURRENCY)
        )
        self._throttle_lock = threading.Lock()
        self._last_request_at: float = 0.0
        # `client` injectable pour les tests (httpx.MockTransport) : aucun
        # appel reseau reel n'est necessaire pour verifier retry/backoff/detection.
        self._client = client or httpx.Client(
            timeout=httpx.Timeout(self._timeout),
            headers={"User-Agent": self._user_agent, "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8"},
            follow_redirects=True,
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "HttpFetcher":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _throttle(self) -> None:
        with self._throttle_lock:
            elapsed = time.monotonic() - self._last_request_at
            wait_for = self._delay_seconds - elapsed
            if wait_for > 0:
                time.sleep(wait_for)
            self._last_request_at = time.monotonic()

    def get(self, url: str, headers: Optional[Dict[str, str]] = None) -> FetchResult:
        """Recupere `url`, avec retry/backoff sur les pannes transitoires uniquement.

        Leve `SourceBlockedError` (import differe pour eviter un cycle, voir
        `errors.py`) immediatement, sans retry, des qu'un challenge anti-bot est
        detecte : reessayer un blocage volontaire du site source serait a la
        fois inutile et discourtois (voir plan_scraping.md section 4).
        """
        from app.services.scraping.errors import SourceBlockedError  # evite l'import circulaire au chargement

        last_error: Optional[Exception] = None
        for attempt in range(self._max_retries + 1):
            self._throttle()
            with self._semaphore:
                try:
                    response = self._client.get(url, headers=headers)
                except httpx.TimeoutException as exc:
                    last_error = ScrapingTimeoutError(f"Timeout sur {url}")
                    logger.warning("scraping.fetch.timeout url=%s attempt=%d", url, attempt + 1)
                except httpx.RequestError as exc:
                    last_error = NetworkError(f"Erreur reseau sur {url}: {exc}")
                    logger.warning("scraping.fetch.network_error url=%s attempt=%d error=%s", url, attempt + 1, exc)
                else:
                    if _looks_like_challenge(response):
                        raise SourceBlockedError(
                            f"Source protegee par un challenge anti-bot (Cloudflare) : {url}"
                        )
                    if response.status_code == 429:
                        retry_after = float(response.headers.get("retry-after", "0") or 0.0)
                        last_error = RateLimitError(f"429 sur {url}", retry_after_seconds=retry_after)
                    elif response.status_code in _RETRYABLE_STATUS:
                        last_error = SourceUnavailableError(
                            f"Erreur serveur {response.status_code} sur {url}"
                        )
                    else:
                        return FetchResult(
                            url=url,
                            status_code=response.status_code,
                            text=response.text,
                            final_url=str(response.url),
                        )

            if attempt < self._max_retries:
                backoff = (2**attempt) + random.uniform(0, 0.5)
                if isinstance(last_error, RateLimitError) and last_error.retry_after_seconds:
                    backoff = max(backoff, last_error.retry_after_seconds)
                logger.info("scraping.fetch.retry url=%s attempt=%d wait=%.1fs", url, attempt + 1, backoff)
                time.sleep(backoff)

        assert last_error is not None
        raise last_error
