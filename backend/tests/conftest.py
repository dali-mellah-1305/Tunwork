"""Fixtures de test.

Les tests s'executent sur une base MongoDB simulee en memoire (`mongomock`),
afin de rester independants d'une instance MongoDB reelle - meme principe
que la base SQLite en memoire utilisee avant la migration.
"""

import os
import sys
from pathlib import Path
from typing import Generator

import mongomock
import pytest
from fastapi.testclient import TestClient
from pymongo.database import Database

# Permet `import app...` lorsque pytest est lance depuis backend/
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-not-used-in-production")
os.environ.setdefault("ENVIRONMENT", "test")
# Les tests creent couramment plusieurs comptes avec un meme client (donc un
# meme cookie appareil) : la limite d'inscriptions est testee a part
# (test_signup_guard.py), qui la reactive explicitement.
os.environ.setdefault("SIGNUP_MAX_PER_DEVICE", "0")
os.environ.setdefault("SIGNUP_MAX_PER_IP", "0")
# L'OCR par vision est active explicitement par ses propres tests : ailleurs, le
# LLM simule d'un test ne doit pas recevoir aussi la transcription des pages.
os.environ.setdefault("OCR_VISION_ENABLED", "false")

from app.database import get_db  # noqa: E402
from app.database.mongo import _ensure_indexes  # noqa: E402
from app.main import app  # noqa: E402

_mongo_client = mongomock.MongoClient()


def _test_database() -> Database:
    return _mongo_client["test"]


@pytest.fixture(autouse=True)
def _database() -> Generator[None, None, None]:
    """Recree une base Mongo (mongomock) vierge avant chaque test."""
    _mongo_client.drop_database("test")
    _ensure_indexes(_test_database())
    yield


@pytest.fixture(autouse=True)
def _disable_real_external_llm_calls(monkeypatch) -> Generator[None, None, None]:
    """Aucun test ne depend d'une cle LLM presente sur la machine.

    Les tests de routage remplacent explicitement ces doubles par leurs
    clients controles.
    """
    from app.services.ai import service as ai_service

    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ())
    ai_service._model_cooldowns.clear()  # etat du processus : jamais d'un test a l'autre
    yield
    ai_service._model_cooldowns.clear()


@pytest.fixture
def db_session() -> Generator[Database, None, None]:
    yield _test_database()


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Client HTTP branche sur la base de test."""

    def _override_get_db() -> Generator[Database, None, None]:
        yield _test_database()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def valid_payload() -> dict:
    return {
        "full_name": "Camille Moreau",
        "email": "camille@example.com",
        "password": "MotDePasse123",
        "password_confirm": "MotDePasse123",
        "accept_terms": True,
    }
