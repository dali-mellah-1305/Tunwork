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
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == settings.AI_MODEL
    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_falls_back_on_server_error(monkeypatch):
    exc = _status_error(openai.InternalServerError, 503)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert model == settings.AI_MODEL


def test_complete_does_not_fall_back_on_auth_error(monkeypatch):
    """Cle invalide : le modele de secours echouerait pareil, rejouer est inutile."""
    exc = _status_error(openai.AuthenticationError, 401)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.BASETEN_MODEL]  # GLM-5.2 jamais tente


def test_complete_does_not_fall_back_on_bad_request(monkeypatch):
    exc = _status_error(openai.BadRequestError, 400)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.BASETEN_MODEL]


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

    fake_client = _AlwaysFailingClient()
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")


def test_parse_cv_text_surfaces_fallback_model(monkeypatch):
    exc = _status_error(openai.RateLimitError, 429)
    fake_client = _FallbackClient(exc, success_content='{"personal_info": {"first_name": "Camille"}}')
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    result = ai_service.parse_cv_text("Camille Moreau, développeuse.")

    assert result["personal_info"]["first_name"] == "Camille"
    assert result["_ai_fallback_model"] == settings.AI_MODEL


def test_complete_falls_back_on_retired_model(monkeypatch):
    """Modele retire du catalogue fournisseur (410) - vecu en pratique le 2026-08-24."""
    exc = _status_error(openai.APIStatusError, 410)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == settings.AI_MODEL


def test_complete_falls_back_on_model_not_provisioned(monkeypatch):
    """Modele non active pour le compte (404 "Function not found for account") -
    vecu en pratique le 2026-08-26 sur plusieurs modeles NVIDIA tiers."""
    exc = _status_error(openai.NotFoundError, 404)
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == settings.AI_MODEL


# --------------------------------------------------------------------------
# Chaine stricte a 2 niveaux (Baseten/GLM-5.3-Flash -> NVIDIA/GLM-5.2)
# --------------------------------------------------------------------------


class _ChainClient:
    """Echoue sur les N premiers appels (une exception par tentative), reussit ensuite.

    Si `failures` a autant d'entrees que de modeles dans la chaine, ne reussit jamais.
    """

    def __init__(self, failures, success_content="Contenu genere par le dernier modele de la chaine."):
        self._failures = list(failures)
        self._success_content = success_content
        self.calls_by_model = []

        class _Completions:
            def create(inner_self, **kwargs):
                index = len(self.calls_by_model)
                self.calls_by_model.append(kwargs["model"])
                if index < len(self._failures):
                    raise self._failures[index]
                return _FakeResponse(self._success_content)

        class _Chat:
            def __init__(inner_self):
                inner_self.completions = _Completions()

        self.chat = _Chat()


class _StreamClient:
    """Flux OpenAI-compatible Baseten, avec statistiques d'usage finales."""

    def __init__(self, fragments=("Reponse ", "du modele principal."), finish_reason="stop"):
        self.calls = []
        self._fragments = fragments
        self._finish_reason = finish_reason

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
                    usage = type(
                        "Usage",
                        (),
                        {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17},
                    )()
                    yield type("Chunk", (), {"choices": [choice], "usage": usage})()

                return _chunks()

        self.chat = type("Chat", (), {"completions": _Completions()})()


class _NoCallClient:
    def __init__(self):
        class _Completions:
            def create(inner_self, **kwargs):
                raise AssertionError("GLM-5.2 ne devait pas etre appele")

        self.chat = type("Chat", (), {"completions": _Completions()})()


def test_complete_uses_primary_model_only_when_it_succeeds(monkeypatch):
    """Scenario A : le modele principal repond, aucun autre modele n'est appele."""
    primary_client = _StreamClient()
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: primary_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: _NoCallClient())
    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: _NoCallClient())

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse du modele principal."
    assert model == settings.BASETEN_MODEL
    assert len(primary_client.calls) == 1
    call = primary_client.calls[0]
    assert call["model"] == settings.BASETEN_MODEL
    assert call["stream"] is True
    assert call["stream_options"] == {
        "include_usage": True,
        "continuous_usage_stats": True,
    }


def test_complete_falls_back_to_glm52_without_calling_gemini(monkeypatch):
    """Apres l'echec Baseten, GLM-5.2 repond et Gemini reste inutilise."""
    failures = [_status_error(openai.APIStatusError, 410)]
    fake_client = _ChainClient(failures, success_content="Reponse de GLM-5.2.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: _NoCallClient())

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse de GLM-5.2."
    assert model == settings.AI_MODEL
    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_raises_controlled_error_when_both_tiers_fail(monkeypatch):
    """Sans Gemini configure, les deux GLM en echec produisent une erreur controlee."""
    failures = [
        _status_error(openai.APIStatusError, 410),
        _status_error(openai.RateLimitError, 429),
    ]
    fake_client = _ChainClient(failures)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_uses_gemini_only_after_both_glms_fail(monkeypatch):
    """GLM-5.3 indisponible puis GLM-5.2 en timeout : Gemini repond en dernier."""
    failures = [
        _status_error(openai.InternalServerError, 503),
        openai.APITimeoutError(request=_FAKE_REQUEST),
    ]
    fake_client = _ChainClient(failures, success_content="Reponse de Gemini.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse de Gemini."
    assert model == settings.GEMINI_MODEL
    assert fake_client.calls_by_model == [
        settings.BASETEN_MODEL,
        settings.AI_MODEL,
        settings.GEMINI_MODEL,
    ]


def test_nonrecoverable_glm52_error_does_not_call_gemini(monkeypatch):
    """Une requete invalide sur GLM-5.2 n'est pas masquee par Gemini."""
    failures = [
        _status_error(openai.InternalServerError, 503),
        _status_error(openai.BadRequestError, 400),
    ]
    fake_client = _ChainClient(failures, success_content="Gemini ne doit pas repondre.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_falls_back_on_timeout(monkeypatch):
    """Scenario F : le modele principal depasse le timeout -> bascule propre vers le suivant."""
    timeout_exc = openai.APITimeoutError(request=_FAKE_REQUEST)
    fake_client = _ChainClient([timeout_exc], success_content="Reponse apres timeout.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse apres timeout."
    assert model == settings.AI_MODEL
    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_non_recoverable_error_stops_chain_immediately(monkeypatch):
    """Scenario H : une erreur non recuperable (cle invalide) n'est jamais masquee par la chaine."""
    fake_client = _ChainClient([_status_error(openai.AuthenticationError, 401)])
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.BASETEN_MODEL]


def test_complete_falls_back_on_context_window_error(monkeypatch):
    response = httpx.Response(400, request=_FAKE_REQUEST)
    exc = openai.BadRequestError(
        "limite de contexte simulee",
        response=response,
        body={"error": {"code": "context_length_exceeded"}},
    )
    fake_client = _FallbackClient(exc)
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: fake_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fake_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == settings.AI_MODEL
    assert fake_client.calls_by_model == [settings.BASETEN_MODEL, settings.AI_MODEL]


def test_complete_falls_back_when_primary_finishes_at_token_limit(monkeypatch):
    primary_client = _StreamClient(fragments=("reponse incomplete",), finish_reason="length")
    fallback_client = _FakeClient("Reponse complete de GLM-5.2.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: primary_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fallback_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse complete de GLM-5.2."
    assert model == settings.AI_MODEL


def test_complete_falls_back_when_primary_stream_is_interrupted(monkeypatch):
    class _InterruptedCompletions:
        def create(self, **kwargs):
            def _chunks():
                delta = type("Delta", (), {"content": None})()
                choice = type("Choice", (), {"delta": delta, "finish_reason": None})()
                yield type("Chunk", (), {"choices": [choice], "usage": None})()
                raise openai.APIConnectionError(request=_FAKE_REQUEST)

            return _chunks()

    primary_client = type(
        "PrimaryClient",
        (),
        {"chat": type("Chat", (), {"completions": _InterruptedCompletions()})()},
    )()
    fallback_client = _FakeClient("Reponse apres interruption du stream.")
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: primary_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: fallback_client)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse apres interruption du stream."
    assert model == settings.AI_MODEL


def test_logs_never_include_provider_secret(monkeypatch, caplog):
    primary_client = _StreamClient()
    monkeypatch.setattr(ai_service, "get_baseten_client", lambda: primary_client)
    monkeypatch.setattr(ai_service, "get_client", lambda: _NoCallClient())
    monkeypatch.setattr(ai_service, "get_gemini_client", lambda: _NoCallClient())
    sentinel_secret = "baseten-secret-must-not-appear"
    gemini_sentinel_secret = "gemini-secret-must-not-appear"
    monkeypatch.setattr(settings, "BASETEN_API_KEY", sentinel_secret)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", gemini_sentinel_secret)

    with caplog.at_level("INFO", logger="tunwork.ai"):
        ai_service._complete_with_model("system", "user")

    assert sentinel_secret not in caplog.text
    assert gemini_sentinel_secret not in caplog.text
