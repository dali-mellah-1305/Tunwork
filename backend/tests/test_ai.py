"""Tests d'integration des routes IA.

Le client OpenAI reel n'est jamais appele : `get_gemini_clients` est remplace par des
faux clients renvoyant un contenu controle, ou par un tuple vide pour simuler un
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
        self.finish_reason: str | None = None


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
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (fake_client,))
    return fake_client


@pytest.fixture
def ai_unavailable(monkeypatch):
    """Simule un service IA non configure (pas de cle API)."""
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ())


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


def test_retired_generator_is_not_exposed(client, valid_payload):
    _register_and_login(client, valid_payload)
    assert client.post("/api/ai/generate", json={"cv_id": 1}).status_code == 404


# --------------------------------------------------------------------------
# Chaine Gemini : GEMINI_MODEL puis GEMINI_FALLBACK_MODELS (voir _complete_with_model)
#
# Construit de vraies exceptions du SDK openai (pas des doubles maison) pour
# que le test exerce le meme isinstance()/status_code que le code de
# production verra reellement.
# --------------------------------------------------------------------------

_FAKE_REQUEST = httpx.Request("POST", "https://example.test/chat/completions")
_FALLBACK_MODEL = "gemini-3.5-flash"


def _status_error(cls, status_code):
    response = httpx.Response(status_code, request=_FAKE_REQUEST)
    return cls("erreur simulee", response=response, body=None)


class _ChainClient:
    """Echoue sur les N premiers appels (une exception par tentative), reussit ensuite."""

    def __init__(self, failures=(), success_content="Contenu genere par le modele de secours.", finish_reasons=()):
        self._failures = list(failures)
        self._success_content = success_content
        self._finish_reasons = list(finish_reasons)
        self.calls_by_model = []

        class _Completions:
            def create(inner_self, **kwargs):
                index = len(self.calls_by_model)
                self.calls_by_model.append(kwargs["model"])
                if index < len(self._failures):
                    raise self._failures[index]
                response = _FakeResponse(self._success_content)
                if index < len(self._finish_reasons):
                    response.choices[0].finish_reason = self._finish_reasons[index]
                return response

        self.chat = type("Chat", (), {"completions": _Completions()})()


@pytest.fixture
def gemini_chain(monkeypatch):
    """Configure GEMINI_MODEL + un modele de repli et renvoie une fabrique de client."""
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", _FALLBACK_MODEL)

    def _install(client):
        monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (client,))
        return client

    return _install


def test_chain_is_gemini_only(gemini_chain):
    gemini_chain(_ChainClient())

    chain = ai_service._build_attempt_chain()

    assert [(tier.provider, tier.model, tier.role) for tier in chain] == [
        ("gemini", settings.GEMINI_MODEL, "primary"),
        ("gemini", _FALLBACK_MODEL, "fallback"),
    ]


def test_chain_is_empty_without_gemini_key(monkeypatch):
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ())

    assert ai_service._build_attempt_chain() == []
    assert ai_service.is_configured() is False


# --------------------------------------------------------------------------
# Pool de cles Cavi : chaque modele est essaye avec chaque cle
# --------------------------------------------------------------------------


def _pool(monkeypatch, *clients):
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", _FALLBACK_MODEL)
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: clients)


def test_chain_tries_every_key_before_next_model(monkeypatch):
    first, second = _ChainClient(), _ChainClient()
    _pool(monkeypatch, first, second)

    chain = ai_service._build_attempt_chain()

    assert [(tier.model, tier.key_index) for tier in chain] == [
        (settings.GEMINI_MODEL, 0),
        (settings.GEMINI_MODEL, 1),
        (_FALLBACK_MODEL, 0),
        (_FALLBACK_MODEL, 1),
    ]
    assert chain[0].client is first and chain[1].client is second


def test_rate_limited_key_falls_back_to_next_key_same_model(monkeypatch):
    first = _ChainClient([_status_error(openai.RateLimitError, 429)])
    second = _ChainClient(success_content="Reponse de la deuxieme cle.")
    _pool(monkeypatch, first, second)

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse de la deuxieme cle."
    assert model == settings.GEMINI_MODEL
    assert first.calls_by_model == [settings.GEMINI_MODEL]
    assert second.calls_by_model == [settings.GEMINI_MODEL]


@pytest.mark.parametrize('failure', [
    openai.APITimeoutError(request=_FAKE_REQUEST),
    openai.APIConnectionError(request=_FAKE_REQUEST),
])
def test_unresponsive_key_tries_next_key(monkeypatch, failure):
    first = _ChainClient([failure])
    second = _ChainClient(success_content='OK')
    _pool(monkeypatch, first, second)

    content, model = ai_service._complete_with_model('system', 'user')

    assert content == 'OK'
    assert model == settings.GEMINI_MODEL
    assert first.calls_by_model == [settings.GEMINI_MODEL]
    assert second.calls_by_model == [settings.GEMINI_MODEL]


def test_overloaded_model_skips_its_other_keys(monkeypatch):
    """Un 503 (modele surcharge) touche toutes les cles : on passe au modele suivant."""
    first = _ChainClient([_status_error(openai.InternalServerError, 503)], success_content="Repli.")
    second = _ChainClient(success_content="Ne doit pas etre appele avec le modele surcharge.")
    _pool(monkeypatch, first, second)

    content, model = ai_service._complete_with_model("system", "user")

    assert model == _FALLBACK_MODEL
    assert content == "Repli."
    assert first.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL]
    assert second.calls_by_model == []


def test_rejected_key_falls_back_to_next_key(monkeypatch):
    """Une cle revoquee du pool (401) ne bloque pas les autres cles."""
    first = _ChainClient([_status_error(openai.AuthenticationError, 401)])
    second = _ChainClient(success_content="OK")
    _pool(monkeypatch, first, second)

    content, _model = ai_service._complete_with_model("system", "user")

    assert content == "OK"


def test_chain_stops_when_budget_is_exhausted(monkeypatch):
    first = _ChainClient([openai.APITimeoutError(request=_FAKE_REQUEST)])
    second = _ChainClient(success_content="Ne doit pas etre appele.")
    _pool(monkeypatch, first, second)
    monkeypatch.setattr(settings, "GEMINI_CHAIN_BUDGET_SECONDS", 0)

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert first.calls_by_model == [] and second.calls_by_model == []


def test_each_call_timeout_is_capped_by_remaining_budget(monkeypatch):
    seen = {}

    class _Completions:
        def create(self, **kwargs):
            seen.update(kwargs)
            return _FakeResponse("OK")

    client = type("Client", (), {"chat": type("Chat", (), {"completions": _Completions()})()})()
    _pool(monkeypatch, client)
    monkeypatch.setattr(settings, "GEMINI_TIMEOUT_SECONDS", 90)
    monkeypatch.setattr(settings, "GEMINI_CHAIN_BUDGET_SECONDS", 30)

    ai_service._complete_with_model("system", "user")

    assert 0 < seen["timeout"] <= 30


def test_complete_uses_primary_model_only_when_it_succeeds(gemini_chain):
    fake_client = gemini_chain(_ChainClient(success_content="Reponse du modele principal."))

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse du modele principal."
    assert model == settings.GEMINI_MODEL
    assert fake_client.calls_by_model == [settings.GEMINI_MODEL]


@pytest.mark.parametrize(
    "exc",
    [
        _status_error(openai.RateLimitError, 429),
        _status_error(openai.InternalServerError, 503),
        _status_error(openai.APIStatusError, 410),
        _status_error(openai.NotFoundError, 404),
        openai.APITimeoutError(request=_FAKE_REQUEST),
        openai.APIConnectionError(request=_FAKE_REQUEST),
    ],
)
def test_complete_falls_back_on_recoverable_error(gemini_chain, exc):
    fake_client = gemini_chain(_ChainClient([exc]))

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Contenu genere par le modele de secours."
    assert model == _FALLBACK_MODEL
    assert fake_client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL]


def test_complete_falls_back_on_context_window_error(gemini_chain):
    response = httpx.Response(400, request=_FAKE_REQUEST)
    exc = openai.BadRequestError(
        "limite de contexte simulee",
        response=response,
        body={"error": {"code": "context_length_exceeded"}},
    )
    fake_client = gemini_chain(_ChainClient([exc]))

    _content, model = ai_service._complete_with_model("system", "user")

    assert model == _FALLBACK_MODEL
    assert fake_client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL]


def test_complete_falls_back_when_primary_finishes_at_token_limit(gemini_chain):
    fake_client = gemini_chain(_ChainClient(success_content="Reponse complete.", finish_reasons=["length"]))

    content, model = ai_service._complete_with_model("system", "user")

    assert content == "Reponse complete."
    assert model == _FALLBACK_MODEL
    assert fake_client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL]


@pytest.mark.parametrize(
    "exc",
    [
        _status_error(openai.AuthenticationError, 401),
        _status_error(openai.BadRequestError, 400),
    ],
)
def test_complete_does_not_fall_back_on_non_recoverable_error(gemini_chain, exc):
    """Cle invalide ou requete invalide : le repli echouerait pareil, rejouer est inutile."""
    fake_client = gemini_chain(_ChainClient([exc]))

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.GEMINI_MODEL]


def test_complete_raises_when_all_models_fail(gemini_chain):
    failures = [_status_error(openai.RateLimitError, 429), _status_error(openai.RateLimitError, 429)]
    fake_client = gemini_chain(_ChainClient(failures))

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")

    assert fake_client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL]


def test_parse_cv_text_surfaces_fallback_model(gemini_chain):
    exc = _status_error(openai.RateLimitError, 429)
    gemini_chain(_ChainClient([exc], success_content='{"personal_info": {"first_name": "Camille"}}'))

    result = ai_service.parse_cv_text("Camille Moreau, développeuse.")

    assert result["personal_info"]["first_name"] == "Camille"
    assert result["_ai_fallback_model"] == _FALLBACK_MODEL


def test_parse_cv_text_does_not_flag_primary_model(gemini_chain):
    gemini_chain(_ChainClient(success_content='{"personal_info": {"first_name": "Camille"}}'))

    result = ai_service.parse_cv_text("Camille Moreau, développeuse.")

    assert "_ai_fallback_model" not in result


def test_logs_never_include_provider_secret(gemini_chain, monkeypatch, caplog):
    gemini_chain(_ChainClient())
    sentinel_secret = "gemini-secret-must-not-appear"
    monkeypatch.setattr(settings, "GEMINI_API_KEY", sentinel_secret)

    with caplog.at_level("INFO", logger="tunwork.ai"):
        ai_service._complete_with_model("system", "user")

    assert sentinel_secret not in caplog.text



def test_complete_json_forwards_temperature_and_max_tokens(monkeypatch):
    seen = {}

    def fake(system, user, max_tokens=1024, temperature=0.7):
        seen.update(system=system, user=user, max_tokens=max_tokens, temperature=temperature)
        return '{"ok": true}', "gemini-test"

    monkeypatch.setattr(ai_service, "_complete_with_model", fake)

    assert ai_service.complete_json("sys", "usr", max_tokens=300, temperature=0.2) == {"ok": True}
    assert seen == {"system": "sys", "user": "usr", "max_tokens": 300, "temperature": 0.2}


def test_complete_json_raises_on_invalid_json(monkeypatch):
    monkeypatch.setattr(ai_service, "_complete_with_model", lambda *a, **kw: ("pas du json", "gemini-test"))

    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service.complete_json("sys", "usr", max_tokens=100)


def test_complete_text_uses_defaults(monkeypatch):
    seen = {}

    def fake(system, user, max_tokens=1024, temperature=0.7):
        seen.update(max_tokens=max_tokens, temperature=temperature)
        return " texte ", "gemini-test"

    monkeypatch.setattr(ai_service, "_complete_with_model", fake)

    assert ai_service.complete_text("sys", "usr") == " texte "
    assert seen == {"max_tokens": 1024, "temperature": 0.7}


def test_rewrite_is_rate_limited(client, valid_payload, ai_configured, monkeypatch):
    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 1)
    _register_and_login(client, valid_payload)

    body = {"text": "Gestion clients", "action": "reformulate"}
    assert client.post("/api/ai/rewrite", json=body).status_code == 200
    limited = client.post("/api/ai/rewrite", json=body)

    assert limited.status_code == 429
    assert limited.headers["Retry-After"] == "60"


def test_text_routes_share_one_rate_limit_budget(client, valid_payload, ai_configured, monkeypatch):
    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 1)
    _register_and_login(client, valid_payload)

    assert client.post("/api/ai/rewrite", json={"text": "x", "action": "reformulate"}).status_code == 200
    experience = {"job_title": "Dev", "company": "Acme", "description": "API"}
    assert client.post("/api/ai/experience/improve", json=experience).status_code == 429


def test_summary_is_rate_limited(client, valid_payload, ai_configured, monkeypatch):
    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 1)
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    assert client.post("/api/ai/summary", json={"cv_id": cv_id}).status_code == 200
    assert client.post("/api/ai/summary", json={"cv_id": cv_id}).status_code == 429


def test_experience_improve_rejects_too_many_missions(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    payload = {"job_title": "Dev", "company": "Acme", "description": "API", "missions": ["m"] * 21}

    assert client.post("/api/ai/experience/improve", json=payload).status_code == 422


def test_experience_improve_rejects_oversized_achievement(client, valid_payload, ai_configured):
    _register_and_login(client, valid_payload)
    payload = {"job_title": "Dev", "company": "Acme", "description": "API", "achievements": ["x" * 501]}

    assert client.post("/api/ai/experience/improve", json=payload).status_code == 422


# --------------------------------------------------------------------------
# Mise a l'ecart temporaire d'un modele en panne (cooldown)
# --------------------------------------------------------------------------


def test_server_error_sidelines_the_model_for_the_next_calls(gemini_chain):
    client = gemini_chain(_ChainClient([_status_error(openai.InternalServerError, 503)]))

    first = ai_service._complete_with_model("system", "user")
    second = ai_service._complete_with_model("system", "user")

    assert first[1] == _FALLBACK_MODEL and second[1] == _FALLBACK_MODEL
    # Primaire (503), repli, puis - sans reperdre de temps sur le primaire - repli directement.
    assert client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL, _FALLBACK_MODEL]


def test_sidelined_model_is_tried_again_after_the_cooldown(gemini_chain, monkeypatch):
    client = gemini_chain(_ChainClient([_status_error(openai.InternalServerError, 503)]))
    ai_service._complete_with_model("system", "user")

    monkeypatch.setitem(ai_service._model_cooldowns, settings.GEMINI_MODEL, 0.0)  # delai ecoule
    _content, model = ai_service._complete_with_model("system", "user")

    assert model == settings.GEMINI_MODEL
    assert client.calls_by_model[-1] == settings.GEMINI_MODEL


def test_cooldown_is_disabled_by_zero(gemini_chain, monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_MODEL_COOLDOWN_SECONDS", 0)
    client = gemini_chain(_ChainClient([_status_error(openai.InternalServerError, 503)]))

    ai_service._complete_with_model("system", "user")
    ai_service._complete_with_model("system", "user")

    assert client.calls_by_model == [settings.GEMINI_MODEL, _FALLBACK_MODEL, settings.GEMINI_MODEL]


def test_a_rate_limited_key_or_a_token_limit_does_not_sideline_the_model(gemini_chain):
    client = gemini_chain(_ChainClient([_status_error(openai.RateLimitError, 429)]))

    ai_service._complete_with_model("system", "user")
    ai_service._complete_with_model("system", "user")

    assert ai_service._model_cooldowns == {}
    assert client.calls_by_model[-1] == settings.GEMINI_MODEL


def test_never_sidelines_every_model_at_once(gemini_chain):
    client = gemini_chain(
        _ChainClient([_status_error(openai.InternalServerError, 503), _status_error(openai.InternalServerError, 503)])
    )
    with pytest.raises(ai_service.AIServiceUnavailableError):
        ai_service._complete_with_model("system", "user")
    assert set(ai_service._model_cooldowns) == {settings.GEMINI_MODEL, _FALLBACK_MODEL}

    content, _model = ai_service._complete_with_model("system", "user")  # tous ecartes : on retente quand meme

    assert content and len(client.calls_by_model) == 3
