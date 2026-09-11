"""Tests de l'instrumentation des tokens IA (tokens.md §4/§10).

Le client OpenAI reel n'est jamais appele : des faux clients renvoient un
`usage` controle (ou aucun), exactement comme `test_ai.py`. Ce fichier ne
verifie pas a nouveau la logique de repli de `_complete_with_model` (deja
couverte par `test_ai.py`) : il verifie que chaque appel fournisseur
reellement execute et porteur d'un usage produit exactement un enregistrement
`ai_usage`, correctement attribue, sans jamais en fabriquer un a partir de
rien.
"""

import httpx
import openai
import pytest

from app.core.config import settings
from app.services.ai import service as ai_service
from app.services.ai import usage_context

_FAKE_REQUEST = httpx.Request("POST", "https://example.test/chat/completions")


def _status_error(cls, status_code):
    response = httpx.Response(status_code, request=_FAKE_REQUEST)
    return cls("erreur simulee", response=response, body=None)


# --------------------------------------------------------------------------
# Faux clients OpenAI-compatibles (paliers non-streames : nvidia/gemini/openrouter)
# --------------------------------------------------------------------------


class _FakeUsage:
    def __init__(self, prompt_tokens, completion_tokens, total_tokens=None, **extra):
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens if total_tokens is not None else prompt_tokens + completion_tokens
        self._extra = extra
        for key, value in extra.items():
            setattr(self, key, value)

    def model_dump(self):
        data = {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }
        data.update(self._extra)
        return data


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content, finish_reason="stop"):
        self.message = _FakeMessage(content)
        self.finish_reason = finish_reason


class _FakeResponse:
    def __init__(self, content, usage=None, finish_reason="stop"):
        self.choices = [_FakeChoice(content, finish_reason)]
        self.usage = usage


class _FakeCompletions:
    def __init__(self, content, usage=None, finish_reason="stop"):
        self._content = content
        self._usage = usage
        self._finish_reason = finish_reason
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _FakeResponse(self._content, self._usage, self._finish_reason)


class _FakeClient:
    """Palier unique renvoyant toujours la meme reponse (usage inclus ou non)."""

    def __init__(self, content="Contenu genere par le faux client IA.", usage=None, finish_reason="stop"):
        self.completions = _FakeCompletions(content, usage, finish_reason)
        self.chat = type("Chat", (), {"completions": self.completions})()


class _RaisingClient:
    """Leve systematiquement - aucun usage n'est jamais retourne."""

    def __init__(self, exc):
        self._exc = exc

        class _Completions:
            def create(inner_self, **kwargs):
                raise exc

        self.chat = type("Chat", (), {"completions": _Completions()})()


# --------------------------------------------------------------------------
# Faux client en flux (palier baseten, stream=True) - repris de test_ai.py
# --------------------------------------------------------------------------


class _StreamClient:
    def __init__(self, fragments=("Reponse ", "du modele principal."), finish_reason="stop", usage=None):
        self.calls = []
        self._fragments = fragments
        self._finish_reason = finish_reason
        self._usage = usage

        class _Completions:
            def create(inner_self, **kwargs):
                self.calls.append(kwargs)

                def _chunks():
                    for fragment in self._fragments:
                        delta = type("Delta", (), {"content": fragment})()
                        choice = type("Choice", (), {"delta": delta, "finish_reason": None})()
                        yield type("Chunk", (), {"choices": [choice], "usage": None})()
                    delta = type("Delta", (), {"content": None})()
                    choice = type(
                        "Choice", (), {"delta": delta, "finish_reason": self._finish_reason}
                    )()
                    yield type("Chunk", (), {"choices": [choice], "usage": self._usage})()

                return _chunks()

        self.chat = type("Chat", (), {"completions": _Completions()})()


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})
    return client.get("/api/auth/me").json()["id"]


# --------------------------------------------------------------------------
# Scenario A - une generation d'un candidat
# --------------------------------------------------------------------------


def test_summary_generation_records_one_usage_document(client, db_session, valid_payload, monkeypatch):
    fake_client = _FakeClient(usage=_FakeUsage(prompt_tokens=120, completion_tokens=340, total_tokens=460))
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    user_id = _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})
    assert response.status_code == 200

    docs = list(db_session.ai_usage.find({}))
    assert len(docs) == 1
    doc = docs[0]
    assert doc["user_id"] == user_id
    assert doc["cv_id"] == cv_id
    assert doc["feature"] == "summary"
    assert doc["provider"] == "nvidia"
    assert doc["model"] == settings.AI_MODEL
    assert doc["input_tokens"] == 120
    assert doc["output_tokens"] == 340
    assert doc["total_tokens"] == 460
    assert doc["outcome"] == "success"
    assert doc["created_at"] is not None


# --------------------------------------------------------------------------
# Scenario G - generation echouee : aucun usage fabrique
# --------------------------------------------------------------------------


def test_failed_generation_records_nothing(client, db_session, valid_payload, monkeypatch):
    exc = _status_error(openai.AuthenticationError, 401)  # non eligible au repli
    monkeypatch.setattr(ai_service, "get_client", lambda: _RaisingClient(exc))

    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})

    assert response.status_code == 503
    assert db_session.ai_usage.count_documents({}) == 0


# --------------------------------------------------------------------------
# Scenario H - pas de double comptage
# --------------------------------------------------------------------------


def test_two_separate_calls_record_two_documents(client, db_session, valid_payload, monkeypatch):
    fake_client = _FakeClient(usage=_FakeUsage(prompt_tokens=10, completion_tokens=5))
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    for _ in range(2):
        response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})
        assert response.status_code == 200

    assert db_session.ai_usage.count_documents({}) == 2


def test_fallback_records_one_document_per_tier_that_returned_usage(db_session, monkeypatch):
    """Le palier baseten est abandonne (limite de tokens) mais AVAIT deja
    consomme des tokens reels : il compte pour lui-meme (outcome=truncated),
    puis nvidia repond et compte a son tour (outcome=success). Jamais deux
    enregistrements pour le meme palier, jamais de fusion des deux."""
    primary = _StreamClient(
        fragments=("reponse tronquee",),
        finish_reason="length",
        usage=_FakeUsage(prompt_tokens=900, completion_tokens=100),
    )
    fallback = _FakeClient(
        content="Reponse complete du modele de secours.",
        usage=_FakeUsage(prompt_tokens=900, completion_tokens=50),
    )
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: primary)
    monkeypatch.setattr(ai_service, "get_client", lambda: fallback)

    with usage_context.track(db_session, user_id=1, feature="summary"):
        content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse complete du modele de secours."
    assert model == settings.AI_MODEL

    docs = list(db_session.ai_usage.find({}).sort("provider", 1))
    assert len(docs) == 2

    baseten_doc = next(d for d in docs if d["provider"] == "baseten")
    assert baseten_doc["outcome"] == "truncated"
    assert baseten_doc["total_tokens"] == 1000
    assert baseten_doc["model"] == settings.BASETEN_MODEL

    nvidia_doc = next(d for d in docs if d["provider"] == "nvidia")
    assert nvidia_doc["outcome"] == "success"
    assert nvidia_doc["total_tokens"] == 950
    assert nvidia_doc["model"] == settings.AI_MODEL


def test_model_recorded_is_the_tier_that_actually_answered(db_session, monkeypatch):
    """Le modele enregistre doit etre celui qui a reellement repondu, jamais
    settings.AI_MODEL par convention si un autre palier a fourni la reponse."""
    exc = _status_error(openai.APIStatusError, 410)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: _RaisingClient(exc))
    monkeypatch.setattr(
        ai_service,
        "get_client",
        lambda: _FakeClient(content="OK", usage=_FakeUsage(prompt_tokens=1, completion_tokens=1)),
    )

    with usage_context.track(db_session, user_id=7, feature="rewrite"):
        ai_service._complete_with_model("system", "user")

    docs = list(db_session.ai_usage.find({}))
    assert len(docs) == 1  # le palier baseten a leve avant tout usage : rien a enregistrer pour lui
    assert docs[0]["provider"] == "nvidia"
    assert docs[0]["model"] == settings.AI_MODEL


# --------------------------------------------------------------------------
# Normalisation (tokens.md §3)
# --------------------------------------------------------------------------


def test_normalize_usage_reconstructs_total_when_missing():
    usage = type("Usage", (), {"prompt_tokens": 30, "completion_tokens": 12, "total_tokens": None})()
    normalized = usage_context.normalize_usage(usage)
    assert normalized.total_tokens == 42


def test_normalize_usage_uses_provider_total_without_recomputing():
    usage = type("Usage", (), {"prompt_tokens": 30, "completion_tokens": 12, "total_tokens": 45})()
    normalized = usage_context.normalize_usage(usage)
    assert normalized.total_tokens == 45  # jamais 30+12, meme si ca differe


def test_normalize_usage_returns_none_when_provider_gave_nothing():
    assert usage_context.normalize_usage(None) is None


def test_cached_and_reasoning_tokens_do_not_inflate_total_but_are_preserved(db_session):
    usage = _FakeUsage(
        prompt_tokens=500,
        completion_tokens=200,
        total_tokens=700,
        prompt_tokens_details={"cached_tokens": 300},
        completion_tokens_details={"reasoning_tokens": 80},
    )
    with usage_context.track(db_session, user_id=3, feature="summary"):
        usage_context.record(provider="nvidia", model="test-model", usage=usage, outcome="success", latency_ms=10)

    doc = db_session.ai_usage.find_one({})
    assert doc["total_tokens"] == 700  # jamais 700 + 300 + 80
    assert doc["raw_usage"]["prompt_tokens_details"] == {"cached_tokens": 300}
    assert doc["raw_usage"]["completion_tokens_details"] == {"reasoning_tokens": 80}


# --------------------------------------------------------------------------
# Robustesse (tokens.md §9)
# --------------------------------------------------------------------------


def test_record_is_noop_without_active_context(db_session):
    usage_context.record(
        provider="nvidia", model="m", usage=_FakeUsage(1, 1), outcome="success", latency_ms=1
    )
    assert db_session.ai_usage.count_documents({}) == 0


def test_record_survives_db_write_failure(db_session, caplog):
    class _FailingCollection:
        def insert_one(self, document):
            raise RuntimeError("panne mongo simulee")

    class _FailingDb:
        ai_usage = _FailingCollection()

    with usage_context.track(_FailingDb(), user_id=1, feature="summary"):
        # Ne doit lever aucune exception : une panne de monitoring ne casse
        # jamais la generation de CV.
        usage_context.record(
            provider="nvidia", model="m", usage=_FakeUsage(1, 1), outcome="success", latency_ms=1
        )
