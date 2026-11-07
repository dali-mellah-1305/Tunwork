"""Configuration des clients IA compatibles OpenAI."""

from app.core.config import settings
from app.services.ai import client as ai_client
import pytest


@pytest.fixture(autouse=True)
def clear_numbered_keys(monkeypatch):
    for index in range(1, 4):
        monkeypatch.setattr(settings, f"GEMINI_API_KEY_{index}", "")


def test_numbered_keys_join_existing_pool_without_duplicates(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "key-a")
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "key-b")
    monkeypatch.setattr(settings, "GEMINI_API_KEY_1", " key-b ")
    monkeypatch.setattr(settings, "GEMINI_API_KEY_2", "key-c")
    monkeypatch.setattr(settings, "GEMINI_API_KEY_3", "key-d")
    assert settings.gemini_api_keys == ["key-a", "key-b", "key-c", "key-d"]


def test_gemini_clients_empty_without_secret(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "")
    ai_client.get_gemini_clients.cache_clear()
    try:
        assert ai_client.get_gemini_clients() == ()
    finally:
        ai_client.get_gemini_clients.cache_clear()


def test_gemini_models_lists_primary_then_fallbacks_without_duplicates(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.6-flash")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", " gemini-3.5-flash, ,gemini-3.6-flash,gemini-flash-latest")

    assert settings.gemini_models == ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-flash-latest"]


def test_gemini_api_keys_merges_single_key_and_cavi_pool(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "key-a")
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "key-b, key-a,,key-c ")

    assert settings.gemini_api_keys == ["key-a", "key-b", "key-c"]
    assert settings.gemini_is_configured is True


def test_gemini_clients_one_per_key_with_openai_compatible_endpoint(monkeypatch):
    captured = []

    class _OpenAIClient:
        def __init__(self, **kwargs):
            captured.append(kwargs)

    monkeypatch.setattr(ai_client, "OpenAI", _OpenAIClient)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "test-key-1,test-key-2")
    monkeypatch.setattr(
        settings,
        "GEMINI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 90)
    monkeypatch.setattr(settings, "GEMINI_MAX_RETRIES", 0)
    ai_client.get_gemini_clients.cache_clear()
    try:
        assert len(ai_client.get_gemini_clients()) == 2
    finally:
        ai_client.get_gemini_clients.cache_clear()

    # Un seul client HTTP (donc un seul contexte TLS) partage entre les cles.
    http_clients = [kwargs.pop("http_client") for kwargs in captured]
    assert http_clients[0] is http_clients[1]
    http_clients[0].close()
    assert captured == [
        {
            "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
            "api_key": api_key,
            "timeout": 90,
            "max_retries": 0,
        }
        for api_key in ("test-key-1", "test-key-2")
    ]
