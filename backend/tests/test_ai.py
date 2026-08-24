"""Tests d'integration des routes IA.

Le client OpenAI reel n'est jamais appele : `get_client` est remplace par un
faux client renvoyant un contenu controle, ou par None pour simuler un
service non configure / indisponible.
"""

import httpx
import openai
import pytest

from app.core.config import settings
from app.services.ai import service as ai_service


class _FakeMessage:
    def __init__(self, content):
        self.content = content


class _FakeChoice:
    def __init__(self, content):
        self.message = _FakeMessage(content)


class _FakeResponse:
    def __init__(self, content):
        self.choices = [_FakeChoice(content)]


class _FakeCompletions:
    def __init__(self, content):
        self._content = content

    def create(self, **kwargs):
        return _FakeResponse(self._content)


class _FakeChat:
    def __init__(self, content):
        self.completions = _FakeCompletions(content)


class _FakeClient:
    def __init__(self, content="Contenu genere par le faux client IA."):
        self.chat = _FakeChat(content)


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


@pytest.fixture
def ai_configured(monkeypatch):
    """Simule un service IA configure et joignable."""
    fake_client = _FakeClient()
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)
    return fake_client


@pytest.fixture
def ai_unavailable(monkeypatch):
    """Simule un service IA non configure (pas de cle API)."""
    monkeypatch.setattr(ai_service, "get_client", lambda: None)


# --------------------------------------------------------------------------
# Statut
# --------------------------------------------------------------------------


def test_ai_status_requires_authentication(client):
    response = client.get("/api/ai/status")
    assert response.status_code == 401


def test_ai_status_reports_configured_state(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)

    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    assert client.get("/api/ai/status").json()["configured"] is True

    monkeypatch.setattr(ai_service, "is_configured", lambda: False)
    assert client.get("/api/ai/status").json()["configured"] is False


# --------------------------------------------------------------------------
# Resume
# --------------------------------------------------------------------------


def test_generate_summary_returns_suggestion(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})

    assert response.status_code == 200
    assert response.json()["suggestion"] == "Contenu genere par le faux client IA."


def test_generate_summary_unavailable_returns_503(client, valid_payload, ai_unavailable):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})

    assert response.status_code == 503
    assert "indisponible" in response.json()["message"]


def test_generate_summary_owned_by_another_user_returns_404(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(
        client,
        {
            "full_name": "Nadia Lefevre",
            "email": "nadia@example.com",
            "password": "AutreMotDePasse1",
            "password_confirm": "AutreMotDePasse1",
            "accept_terms": True,
        },
    )

    response = client.post("/api/ai/summary", json={"cv_id": cv_id, "style": "concis"})
    assert response.status_code == 404


# --------------------------------------------------------------------------
# Reformulation generique
# --------------------------------------------------------------------------


def test_rewrite_returns_suggestion(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/ai/rewrite", json={"text": "Gestion des clients.", "action": "professional"}
    )

    assert response.status_code == 200
    assert response.json()["suggestion"]


def test_rewrite_invalid_action_returns_422(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post("/api/ai/rewrite", json={"text": "Texte.", "action": "invalide"})

    assert response.status_code == 422


def test_rewrite_unavailable_returns_503(client, valid_payload, ai_unavailable):
    _register_and_login(client, valid_payload)

    response = client.post("/api/ai/rewrite", json={"text": "Texte.", "action": "shorten"})

    assert response.status_code == 503


# --------------------------------------------------------------------------
# Amelioration d'experience
# --------------------------------------------------------------------------


def test_improve_experience_returns_suggestion(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)

    response = client.post(
        "/api/ai/experience/improve",
        json={
            "job_title": "Chargée de clientèle",
            "company": "Acme",
            "description": "Gestion des clients et suivi des commandes.",
        },
    )

    assert response.status_code == 200
    assert response.json()["suggestion"]


# --------------------------------------------------------------------------
# Assistant guide
# --------------------------------------------------------------------------


def test_generate_returns_suggestions_and_flags(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[{"job_title": "Développeuse", "company": "Acme", "description": "Développement web."}],
    )

    response = client.post(
        "/api/ai/generate",
        json={"cv_id": cv_id, "target_job_title": "Développeuse Full Stack", "style": "moderne"},
    )

    assert response.status_code == 200
    body = response.json()
    assert any(item["target"] == "summary" for item in body["suggestions"])
    assert any(item["target"].startswith("experience:") for item in body["suggestions"])
    # Peu de competences renseignees : doit etre signale.
    assert any("compétences" in flag for flag in body["flags"])


def test_generate_flags_missing_sections(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/generate", json={"cv_id": cv_id})

    assert response.status_code == 200
    flags = response.json()["flags"]
    assert "Aucune expérience renseignée." in flags
    assert "Aucune formation renseignée." in flags


def test_generate_unavailable_returns_503(client, valid_payload, ai_unavailable):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/ai/generate", json={"cv_id": cv_id})

    assert response.status_code == 503


# --------------------------------------------------------------------------
# Bascule vers le modele de secours (voir _complete_with_model)
#
# Reproduit en miniature ce qui a ete observe en usage reel : le fournisseur
# NVIDIA renvoyant `openai.RateLimitError` (429) de facon repetee sur le
# modele principal. Construit de vraies exceptions du SDK openai (pas des
# doubles maison) pour que le test exerce le meme isinstance()/status_code
# que le code de production verra reellement.
# --------------------------------------------------------------------------

_FAKE_REQUEST = httpx.Request("POST", "https://example.test/chat/completions")


def _status_error(cls, status_code):
    response = httpx.Response(status_code, request=_FAKE_REQUEST)
    return cls("erreur simulee", response=response, body=None)


class _FallbackClient:
    """Echoue sur le 1er appel (modele principal), reussit sur le 2e (secours)."""

    def __init__(self, first_call_exception, success_content="Contenu genere par le modele de secours."):
        self._first_call_exception = first_call_exception
        self.calls_by_model = []

        class _Completions:
            def create(inner_self, **kwargs):
                self.calls_by_model.append(kwargs["model"])
                if len(self.calls_by_model) == 1:
                    raise self._first_call_exception
                return _FakeResponse(success_content)

        class _Chat:
            def __init__(inner_self):
                inner_self.completions = _Completions()

        self.chat = _Chat()


def test_complete_falls_back_on_rate_limit(monkeypatch):
    exc = _status_error(openai.RateLimitError, 429)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == settings.AI_FALLBACK_MODEL
    assert fake_client.calls_by_model == [settings.AI_MODEL, settings.AI_FALLBACK_MODEL]


def test_complete_falls_back_on_server_error(monkeypatch):
    exc = _status_error(openai.InternalServerError, 503)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert model == settings.AI_FALLBACK_MODEL


def test_complete_does_not_fall_back_on_auth_error(monkeypatch):
    """Cle invalide : le modele de secours echouerait pareil, rejouer est inutile."""
    exc = _status_error(openai.AuthenticationError, 401)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.AI_MODEL]  # jamais tente sur le secours


def test_complete_does_not_fall_back_on_bad_request(monkeypatch):
    exc = _status_error(openai.BadRequestError, 400)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.AI_MODEL]


def test_complete_raises_when_both_models_fail(monkeypatch):
    class _AlwaysFailingCompletions:
        def create(self, **kwargs):
            raise _status_error(openai.RateLimitError, 429)

    class _AlwaysFailingChat:
        def __init__(self):
            self.completions = _AlwaysFailingCompletions()

    class _AlwaysFailingClient:
        def __init__(self):
            self.chat = _AlwaysFailingChat()

    monkeypatch.setattr(ai_service, "get_client", lambda: _AlwaysFailingClient())

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")


def test_parse_cv_text_surfaces_fallback_model(monkeypatch):
    exc = _status_error(openai.RateLimitError, 429)
    fake_client = _FallbackClient(exc, success_content='{"personal_info": {"first_name": "Camille"}}')
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    result = ai_service.parse_cv_text("Camille Moreau, développeuse.")

    assert result["personal_info"]["first_name"] == "Camille"
    assert result["_ai_fallback_model"] == settings.AI_FALLBACK_MODEL
