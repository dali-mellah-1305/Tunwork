"""Utilitaires partages par les tests de scraping (jamais de reseau reel)."""

from pathlib import Path
from typing import Dict, List, Union

from app.services.scraping.http import FetchResult

FIXTURES_DIR = Path(__file__).parent / "fixtures" / "scraping"


def read_fixture(name: str) -> str:
    return (FIXTURES_DIR / name).read_text(encoding="utf-8")


class FakeFetcher:
    """Remplace `HttpFetcher` dans les tests : reponses ou exceptions canned par URL.

    `responses[url]` est soit `(status_code, text)`, soit une instance
    d'exception a lever (pour simuler un reseau en panne/bloque).
    """

    def __init__(self, responses: Dict[str, Union[tuple, Exception]]) -> None:
        self._responses = responses
        self.requested_urls: List[str] = []

    def get(self, url: str, headers=None) -> FetchResult:
        self.requested_urls.append(url)
        entry = self._responses.get(url)
        if entry is None:
            raise AssertionError(f"URL non prevue dans FakeFetcher : {url}")
        if isinstance(entry, Exception):
            raise entry
        status_code, text = entry
        return FetchResult(url=url, status_code=status_code, text=text, final_url=url)

    def close(self) -> None:
        pass

    def __enter__(self) -> "FakeFetcher":
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()


def register_and_login(client, payload: dict) -> None:
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def register_and_login_as_admin(client, db_session, payload: dict) -> None:
    register_and_login(client, payload)
    db_session.users.update_one({"email": payload["email"]}, {"$set": {"role": "ADMIN"}})
