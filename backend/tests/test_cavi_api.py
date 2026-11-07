"""Routes reprises du backend Cavi : /api/resume/generate, /api/resume/improve-text, /api/ats/evaluate."""
import json

from app.services.ai import service as ai
from .test_cv import _register_and_login

GENERATED = {
    "title": "CV Développeuse",
    "personalInfo": {"fullName": "Camille Moreau", "jobTitle": "Développeuse Python", "summary": "Développeuse Python."},
    "experiences": [{"role": "Développeuse", "company": "Acme", "startDate": "2022", "current": True,
                     "bullets": "Développé une API Python."}],
    "skillCategories": [{"categoryName": "Langages", "skills": ["Python", {"name": "React", "level": "Avancé"}]}],
    "languages": ["Français"],
    "certifications": ["AWS"],
    "interests": ["Course"],
}


def _fake_completion(monkeypatch, payload, calls=None):
    monkeypatch.setattr(ai, "is_configured", lambda: True)

    def complete_with_model(system, user, **kwargs):
        if calls is not None:
            calls.append({"system": system, "user": user, **kwargs})
        return (payload if isinstance(payload, str) else json.dumps(payload)), "gemini-3.6-flash"

    monkeypatch.setattr(ai, "_complete_with_model", complete_with_model)


# --------------------------------------------------------------------------
# Authentification : memes regles que le reste de l'API
# --------------------------------------------------------------------------


def test_cavi_routes_require_authentication(client):
    assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python depuis 2022."}).status_code == 401
    assert client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code == 401
    assert client.post("/api/ats/evaluate", json={}).status_code == 401


# --------------------------------------------------------------------------
# /resume/generate
# --------------------------------------------------------------------------


def test_generate_returns_cavi_resume_data_without_fabricated_defaults(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    calls = []
    _fake_completion(monkeypatch, GENERATED, calls)

    response = client.post("/api/resume/generate", json={
        "prompt": "Développeuse Python chez Acme depuis 2022.", "tone": "concise",
        "onePageFit": False, "language": "en", "targetRole": "Backend"})

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["personalInfo"]["fullName"] == "Camille Moreau"
    assert body["experiences"][0]["bullets"] == ["Développé une API Python."]
    assert body["experiences"][0]["id"] == "exp-1"
    skills = body["skillCategories"][0]["skills"]
    assert [skill["name"] for skill in skills] == ["Python", "React"]
    # Cavi inventait « Avancé », « Courant / C1 », « Organisme Agréé » et « 2023 ».
    assert skills[0]["level"] == "" and skills[1]["level"] == "Avancé"
    assert body["languages"][0] == {"id": "lg-1", "language": "Français", "proficiency": ""}
    assert body["certifications"][0]["issuer"] == "" and body["certifications"][0]["date"] == ""
    assert body["theme"]["template"] == "modern"
    assert body["id"].startswith("cv-") and body["lastModified"]
    user = calls[0]["user"]
    assert "Ton : concise" in user and "anglais" in user and "Poste visé : Backend" in user
    assert "N'invente JAMAIS" in calls[0]["system"]


def test_generate_never_writes_a_cv(client, valid_payload, monkeypatch, db_session):
    _register_and_login(client, valid_payload)
    _fake_completion(monkeypatch, GENERATED)
    before = db_session.cvs.count_documents({})

    assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."}).status_code == 200

    assert db_session.cvs.count_documents({}) == before


def test_generate_unavailable_returns_503_instead_of_fake_resume(client, valid_payload):
    """Sans cle (conftest), plus de CV « Alexandre Martin » fabrique comme dans Cavi."""
    _register_and_login(client, valid_payload)

    response = client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."})

    assert response.status_code == 503
    assert "indisponible" in response.json()["message"]


def test_generate_empty_or_invalid_ai_response_returns_503(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    _fake_completion(monkeypatch, {"title": "Vide"})
    assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."}).status_code == 503

    _fake_completion(monkeypatch, "pas du json")
    assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."}).status_code == 503


def test_generate_rejects_short_prompt(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    _fake_completion(monkeypatch, GENERATED)

    assert client.post("/api/resume/generate", json={"prompt": "court"}).status_code == 422


def test_generate_shares_the_compose_generation_quota(client, valid_payload, monkeypatch, db_session):
    _register_and_login(client, valid_payload)
    cv = client.post("/api/cv", json={}).json()
    _fake_completion(monkeypatch, GENERATED)

    for _ in range(3):
        assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."}).status_code == 200

    assert client.get(f"/api/cv/{cv['id']}/compose/quota").json()["remaining"] == 0
    blocked = client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."})
    assert blocked.status_code == 429
    assert db_session.ai_generation_attempts.count_documents({"endpoint": "generate"}) == 3


def test_failed_generation_counts_like_compose(client, valid_payload, monkeypatch, db_session):
    """Regle commune (ai_quota_service.finalize_attempt) : un essai reserve n'est jamais libere."""
    _register_and_login(client, valid_payload)
    cv = client.post("/api/cv", json={}).json()
    _fake_completion(monkeypatch, "pas du json")

    assert client.post("/api/resume/generate", json={"prompt": "Développeuse Python chez Acme."}).status_code == 503

    assert client.get(f"/api/cv/{cv['id']}/compose/quota").json()["remaining"] == 2
    attempt = db_session.ai_generation_attempts.find_one({"endpoint": "generate"})
    assert attempt["status"] == "failed"


# --------------------------------------------------------------------------
# /resume/improve-text
# --------------------------------------------------------------------------


def test_improve_text_returns_original_and_improved(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    calls = []
    monkeypatch.setattr(ai, "_complete", lambda system, user, **kw: calls.append((system, user)) or '"Piloté la relation client."')

    response = client.post("/api/resume/improve-text", json={"text": "Gestion clients", "type": "bullet", "tone": "executive"})

    assert response.status_code == 200, response.text
    assert response.json() == {"original": "Gestion clients", "improved": "Piloté la relation client.", "warnings": []}
    assert "Type : bullet" in calls[0][0] and "Ton : executive" in calls[0][0]


def test_improve_text_unwraps_json_answer(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    monkeypatch.setattr(ai, "_complete", lambda *a, **kw: '{"improved_text": "Coordonné une équipe."}')

    response = client.post("/api/resume/improve-text", json={"text": "Equipe"})

    assert response.json()["improved"] == "Coordonné une équipe."


def test_improve_text_unavailable_returns_503(client, valid_payload):
    _register_and_login(client, valid_payload)

    assert client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code == 503


def test_improve_text_rejects_unknown_type(client, valid_payload):
    _register_and_login(client, valid_payload)

    assert client.post("/api/resume/improve-text", json={"text": "x", "type": "poeme"}).status_code == 422


# --------------------------------------------------------------------------
# /ats/evaluate
# --------------------------------------------------------------------------

COMPLETE_RESUME = {
    "personalInfo": {"fullName": "Camille Moreau", "jobTitle": "Développeuse Python", "email": "c@example.com",
                     "phone": "+216 20 000 000", "location": "Tunis", "linkedin": "linkedin.com/in/camille",
                     "summary": "Développeuse Python orientée qualité, cinq ans d'API et d'automatisation pour des équipes produit."},
    "experiences": [{"role": "Développeuse", "company": "Acme", "bullets": [
        "Développé une API servant 3000 utilisateurs.", "Optimisé les requêtes : -40% de latence.",
        "Automatisé le déploiement continu."]}],
    "skillCategories": [{"categoryName": "Tech", "skills": [{"name": n} for n in
                                                            ["Python", "FastAPI", "SQL", "Docker", "Git", "React"]]}],
}


def test_ats_evaluate_scores_a_complete_resume(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.post("/api/ats/evaluate", json=COMPLETE_RESUME)

    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == {"overallScore", "wordCountScore", "actionVerbsScore", "sectionsCompletenessScore",
                         "quantifiedResultsScore", "formattingScore", "suggestions"}
    assert body["actionVerbsScore"] == 9
    assert body["quantifiedResultsScore"] == 10
    assert body["sectionsCompletenessScore"] == 25 + 15
    assert body["overallScore"] >= 80


def test_ats_evaluate_empty_resume_gives_warnings(client, valid_payload):
    _register_and_login(client, valid_payload)

    body = client.post("/api/ats/evaluate", json={}).json()

    assert body["overallScore"] < 30
    types = [suggestion["type"] for suggestion in body["suggestions"]]
    assert types.count("warning") >= 3


def test_ats_evaluate_does_not_call_ai(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    monkeypatch.setattr(ai, "_complete_with_model", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("appel IA")))

    assert client.post("/api/ats/evaluate", json=COMPLETE_RESUME).status_code == 200


# --------------------------------------------------------------------------
# Gouvernance de /resume/improve-text : debit, usage, faits inventes
# --------------------------------------------------------------------------


def test_improve_text_is_rate_limited(client, valid_payload, monkeypatch):
    from app.core.config import settings

    _register_and_login(client, valid_payload)
    calls = []
    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 1)
    monkeypatch.setattr(ai, "_complete", lambda system, user, **kw: calls.append(1) or "Piloté la relation client.")

    first = client.post("/api/resume/improve-text", json={"text": "Gestion clients"})
    second = client.post("/api/resume/improve-text", json={"text": "Gestion clients"})

    assert first.status_code == 200
    assert second.status_code == 429
    assert second.headers["Retry-After"] == "60"
    assert len(calls) == 1


def test_improve_text_rate_limit_disabled_when_zero(client, valid_payload, monkeypatch):
    from app.core.config import settings

    _register_and_login(client, valid_payload)
    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 0)
    monkeypatch.setattr(ai, "_complete", lambda *a, **kw: "Piloté la relation client.")

    statuses = [client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code for _ in range(3)]

    assert statuses == [200, 200, 200]


def test_improve_text_rate_limit_is_per_user(client, valid_payload, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "AI_TEXT_RATE_LIMIT_PER_MINUTE", 1)
    monkeypatch.setattr(ai, "_complete", lambda *a, **kw: "Piloté la relation client.")

    _register_and_login(client, valid_payload)
    assert client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code == 200
    client.post("/api/auth/logout")

    other = dict(valid_payload, email="autre.utilisateur@example.com")
    _register_and_login(client, other)
    assert client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code == 200


def test_improve_text_records_usage(client, db_session, valid_payload, monkeypatch):
    from .test_ai_usage_tracking import _FakeClient, _FakeUsage

    fake_client = _FakeClient(content="Piloté la relation client.", usage=_FakeUsage(10, 20))
    monkeypatch.setattr(ai, "get_gemini_clients", lambda: (fake_client,))
    _register_and_login(client, valid_payload)

    assert client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).status_code == 200

    docs = list(db_session.ai_usage.find({}))
    assert len(docs) == 1
    assert docs[0]["feature"] == "rewrite"
    assert docs[0]["provider"] == "gemini"
    assert docs[0]["total_tokens"] == 30


def test_improve_text_flags_invented_numbers(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    monkeypatch.setattr(ai, "_complete", lambda *a, **kw: "Géré une équipe de 12 personnes.")

    body = client.post("/api/resume/improve-text", json={"text": "Géré une équipe."}).json()

    assert body["improved"] == "Géré une équipe de 12 personnes."
    assert any("12" in warning for warning in body["warnings"])


def test_improve_text_no_warning_for_pure_rephrasing(client, valid_payload, monkeypatch):
    _register_and_login(client, valid_payload)
    monkeypatch.setattr(ai, "_complete", lambda *a, **kw: "Piloté la relation client.")

    body = client.post("/api/resume/improve-text", json={"text": "Gestion clients"}).json()

    assert body["warnings"] == []


def test_cavi_routes_are_marked_deprecated():
    from app.main import app

    paths = app.openapi()["paths"]
    for path in ("/api/resume/generate", "/api/resume/improve-text", "/api/ats/evaluate"):
        assert paths[path]["post"]["deprecated"] is True


def test_cavi_prompts_forbid_invention():
    from app.services.ai import prompts

    assert "N'invente JAMAIS" in prompts.cavi_generate_system_prompt()
    improve = prompts.cavi_improve_text_system_prompt("bullet", "impactful")
    assert prompts.ANTI_HALLUCINATION_CLAUSE in improve
    assert "Type : bullet" in improve and "Ton : impactful" in improve
