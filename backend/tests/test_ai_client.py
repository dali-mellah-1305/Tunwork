"""Configuration des clients IA compatibles OpenAI."""

from app.core.config import settings
from app.services.ai import client as ai_client


def test_baseten_client_uses_expected_endpoint_model_secret_and_sdk_retry(monkeypatch):
    captured = {}
    sentinel_secret = "test-baseten-key-placeholder"

    class _OpenAIClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(ai_client, "OpenAI", _OpenAIClient)
    monkeypatch.setattr(settings, "BASETEN_API_KEY", sentinel_secret)
    monkeypatch.setattr(settings, "BASETEN_BASE_URL", "https://inference.baseten.co/v1")
    monkeypatch.setattr(settings, "BASETEN_MODEL", "zai-org/GLM-5.3-Flash")
    monkeypatch.setattr(settings, "BASETEN_MAX_RETRIES", 1)
    monkeypatch.setattr(settings, "AI_TIMEOUT_SECONDS", 90)
    ai_client.get_baseten_client.cache_clear()
    try:
        assert ai_client.get_baseten_client() is not None
    finally:
        ai_client.get_baseten_client.cache_clear()

    assert captured == {
        "base_url": "https://inference.baseten.co/v1",
        "api_key": sentinel_secret,
        "timeout": settings.AI_TIMEOUT_SECONDS,
        "max_retries": 1,
    }


def test_gemini_client_uses_openai_compatible_endpoint_and_sdk_retry(monkeypatch):
    captured = {}
    sentinel_secret = "test-gemini-key-placeholder"

    class _OpenAIClient:
        def __init__(self, **kwargs):
            captured.update(kwargs)

    monkeypatch.setattr(ai_client, "OpenAI", _OpenAIClient)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", sentinel_secret)
    monkeypatch.setattr(
        settings,
        "GEMINI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    )
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.7-flash")
    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 90)
    monkeypatch.setattr(settings, "GEMINI_MAX_RETRIES", 1)
    ai_client.get_gemini_client.cache_clear()
    try:
        assert ai_client.get_gemini_client() is not None
    finally:
        ai_client.get_gemini_client.cache_clear()

    assert captured == {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key": sentinel_secret,
        "timeout": 90,
        "max_retries": 1,
    }
