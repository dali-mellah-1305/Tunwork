"""Regressions du contrat enrichi de l'import PaddleOCR."""

from types import SimpleNamespace

import pytest

from app.services import cv_import_service, ocr_service
from app.services.ai import service as ai_service


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def test_build_draft_preserves_rich_values_and_partial_date_precision(monkeypatch):
    structured = {
        "personal_info": {
            "first_name": "Camille",
            "last_name": "Moreau",
            "phone": "+33 6 12 34 56 78",
            "region": "Île-de-France",
            "nationality": "Française",
            "portfolio_url": "portfolio.example/camille",
            "other_links": [{"label": "GitLab", "url": "gitlab.com/camille"}],
        },
        "professional_objective": "Concevoir des produits accessibles.",
        "target_job_title": "Lead développeuse",
        "target_job_description": "Piloter une équipe produit.",
        "target_sector": "Logiciel",
        "target_experience_level": "manager",
        "years_experience": 12,
        "experiences": [
            {
                "job_title": "Développeuse",
                "company": "Acme",
                "city": "Paris",
                "start_date": "2020-01",
                "end_date": "2022-12",
                "missions": ["Développer l'API"],
                "achievements": ["Réduction de latence"],
                "technologies": ["Python"],
            },
            {
                "job_title": "Lead",
                "company": "Beta",
                "start_date": "2021-06",
                "end_date": "2023-06",
            },
            {"job_title": "Poste sans entreprise"},
        ],
        "education": [
            {
                "degree": "Master",
                "institution": "Université",
                "field_of_study": "Informatique",
                "start_date": "2018",
                "end_date": "2020",
            }
        ],
        "skills": ["Python"],
        "skill_details": [
            {"name": "FastAPI", "category": "framework", "level": "avance", "years_experience": 3}
        ],
        "languages": [{"name": "Anglais", "level": None}],
        "certifications": [
            {
                "name": "AWS",
                "issuer": "Amazon",
                "issue_date": "2022-05",
                "credential_id": "ABC",
                "url": "example.com/cert/ABC",
            }
        ],
        "projects": [
            {
                "name": "Portfolio",
                "role": "Créatrice",
                "repository_url": "github.com/camille/portfolio",
                "start_date": "2023",
                "technologies": ["Next.js"],
            }
        ],
        "custom_sections": [
            {
                "kind": "interets",
                "title": "Centres d'intérêt",
                "entries": [{"title": "Photographie"}],
            }
        ],
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft("CV balisé")

    assert draft.personal_info.full_name == "Camille Moreau"
    assert draft.personal_info.portfolio_url == "https://portfolio.example/camille"
    assert draft.personal_info.other_links[0].url == "https://gitlab.com/camille"
    assert len(draft.experiences) == 2
    assert draft.experiences[0].start_date == "2020-01-01"
    assert draft.experiences[0].start_date_precision == "month"
    assert draft.education[0].start_date_precision == "year"
    assert draft.languages[0].level is None
    assert draft.skill_details[0].category == "framework"
    assert draft.skills == ["Python", "FastAPI"]
    assert draft.certifications[0].issue_date_precision == "month"
    assert draft.projects[0].start_date_precision == "year"
    assert draft.custom_sections[0].entries[0].title == "Photographie"
    assert draft.target_job_description == "Piloter une équipe produit."
    assert draft.target_sector == "Logiciel"
    assert draft.target_experience_level == "manager"
    # Deux periodes qui se chevauchent sont fusionnees, pas additionnees.
    assert draft.years_experience == 3
    assert any("incomplètes" in warning for warning in draft.warnings)


def test_build_draft_resolves_evidence_from_real_ocr_blocks(monkeypatch):
    block = ocr_service.OcrBlock(
        block_id="p1:b01",
        order=1,
        label="text",
        text="Camille Moreau",
        bbox=(10, 20, 200, 50),
        layout_confidence=0.94,
    )
    document = ocr_service.OcrDocument(
        engine="PaddleOCR",
        version="3.7.0",
        raw_text="[p1:b01|label=text]\nCamille Moreau",
        pages=(ocr_service.OcrPage(page_number=1, blocks=(block,), width=600, height=800),),
    )
    structured = {
        "personal_info": {"first_name": "Camille", "last_name": "Moreau"},
        "field_evidence": {
            "$.personal_info.first_name": {
                "block_id": "p1:b01",
                "interpretation_confidence": 0.96,
            },
            "$.personal_info.last_name": {
                "block_id": "p9:b99",
                "interpretation_confidence": 0.99,
            },
        },
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft(document.raw_text, document)

    assert draft.personal_info.first_name == "Camille"
    assert draft.personal_info.last_name is None
    evidence = draft.field_evidence["$.personal_info.first_name"]
    assert evidence.source_text == "Camille Moreau"
    assert evidence.page == 1
    assert evidence.bbox == [10.0, 20.0, 200.0, 50.0]
    assert evidence.layout_confidence == 0.94
    assert evidence.coordinate_space == "page_pixels"
    assert evidence.ocr_confidence is None
    assert any("preuve invalide" in warning for warning in draft.warnings)


def test_parse_cv_text_refuses_oversized_input_without_calling_provider(monkeypatch):
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: ((_ for _ in ()).throw(AssertionError("appel interdit")),))
    oversized = "x" * (ai_service.PARSE_CV_MAX_INPUT_CHARS + 1)

    try:
        ai_service.parse_cv_text(oversized)
    except ai_service.CVTextTooLongError:
        pass
    else:  # pragma: no cover - rend l'intention plus lisible qu'un helper externe
        raise AssertionError("Le texte aurait dû être refusé.")


def test_parse_cv_text_uses_full_input_and_deterministic_temperature(monkeypatch):
    calls = []

    class Message:
        content = '{"personal_info": {}}'

    class Choice:
        message = Message()
        finish_reason = "stop"

    class Completions:
        def create(self, **kwargs):
            calls.append(kwargs)
            return type("Response", (), {"choices": [Choice()]})()

    client = type(
        "Client",
        (),
        {"chat": type("Chat", (), {"completions": Completions()})()},
    )()
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (client,))
    source = "x" * 13000

    ai_service.parse_cv_text(source)

    # Texte integral (jamais tronque), delimite comme une donnee (OCR-13).
    assert calls[0]["messages"][1]["content"] == "<document_ocr>\n" + source + "\n</document_ocr>"
    assert calls[0]["temperature"] == 0


def test_email_ocr_correction_is_applied_only_when_unambiguous():
    corrected, warning = cv_import_service._clean_email("camille @ example,com")
    assert corrected == "camille@example.com"
    assert "erreur OCR" in warning

    invalid, _warning = cv_import_service._clean_email("adresse illisible")
    assert invalid is None


def test_phone_uses_phonenumbers_without_inventing_a_country_code():
    assert cv_import_service.phonenumbers is not None

    international, warning = cv_import_service._clean_phone("+33 6 12 34 56 78")
    assert international == "+33612345678"
    assert warning is None

    local, warning = cv_import_service._clean_phone("06 12 34 56 78")
    assert local == "0612345678"
    assert "indicatif pays" in warning

    invalid, _warning = cv_import_service._clean_phone("+999 12345678")
    assert invalid is None


def test_evidence_conflict_out_of_range_and_missing_source_null_values(monkeypatch):
    block = ocr_service.OcrBlock(
        block_id="p1:b01", order=1, label="text", text="Camille", bbox=(1, 2, 3, 4)
    )
    document = ocr_service.OcrDocument(
        engine="PaddleOCR",
        version="3.7.0",
        raw_text="[p1:b01|label=text]\nCamille",
        pages=(ocr_service.OcrPage(page_number=1, blocks=(block,)),),
    )
    structured = {
        "personal_info": {
            "first_name": "Camille",
            "last_name": "Moreau",
            "headline": "Développeuse",
        },
        "field_evidence": {
            "$.personal_info.first_name": {
                "block_id": "p1:b01",
                "interpretation_confidence": 0.9,
                "conflict": True,
            },
            "$.personal_info.last_name": {
                "block_id": "p1:b01",
                "interpretation_confidence": 1.5,
            },
        },
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft(document.raw_text, document)

    assert draft.personal_info.first_name is None
    assert draft.personal_info.last_name is None
    assert draft.personal_info.headline is None
    assert draft.field_evidence == {}
    assert any("preuve invalide" in warning for warning in draft.warnings)
    assert any("sans bloc source" in warning for warning in draft.warnings)


def _document_of(*block_texts):
    blocks = tuple(
        ocr_service.OcrBlock(block_id=f"p1:b{index:02d}", order=index, label="text", text=text)
        for index, text in enumerate(block_texts, start=1)
    )
    page = ocr_service.OcrPage(page_number=1, blocks=blocks)
    return ocr_service.OcrDocument(
        engine="test", version="1", raw_text=ocr_service.document_markdown((page,)), pages=(page,)
    )


def test_values_found_in_the_source_survive_a_forgotten_field_evidence(monkeypatch):
    """Le modele oublie parfois ses preuves : une valeur presente dans le document n'est pas perdue."""
    document = _document_of(
        "COMPÉTENCES\nPython, FastAPI",
        "Lead développeuse - Société Exemple Tech, Tunis\nMars 2022 - Aujourd'hui",
        "linkedin.com/in/camille-exemple | +216 20 123 456",
    )
    structured = {
        "personal_info": {"linkedin_url": "https://www.linkedin.com/in/camille-exemple", "phone": "+21620123456"},
        "skills": ["Python", "FastAPI"],
        "experiences": [{
            "job_title": "Lead développeuse",
            "company": "Société Exemple Tech",
            "start_date": "2022-03",
            "is_current": True,
        }],
        "field_evidence": {},
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft(document.raw_text, document)

    assert draft.ai_structured is True
    assert draft.skills == ["Python", "FastAPI"]
    experience = draft.experiences[0]
    assert (experience.job_title, experience.company) == ("Lead développeuse", "Société Exemple Tech")
    assert experience.start_date == "2022-03-01" and experience.start_date_precision == "month"
    assert experience.is_current is True
    assert draft.personal_info.phone == "+21620123456"
    assert draft.personal_info.linkedin_url
    evidence = draft.field_evidence["$.experiences[0].company"]
    assert evidence.block_id == "p1:b02" and evidence.page == 1
    # Preuve etablie par le serveur : pas de score invente.
    assert evidence.interpretation_confidence is None
    assert not any("sans bloc source" in warning for warning in draft.warnings)


def test_values_absent_from_the_source_are_still_erased(monkeypatch):
    """Le filet anti-hallucination reste entier : une valeur introuvable n'est jamais conservee."""
    document = _document_of("Développeuse Python chez Acme\nMars 2022", "Tunis")
    structured = {
        "personal_info": {"email": "invente@example.com", "city": "Paris", "phone": "+33612345678"},
        "skills": ["Python", "Kubernetes"],
        "experiences": [{"job_title": "Directrice Générale Adjointe", "company": "Acme", "start_date": "2019-03"}],
        "field_evidence": {},
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft(document.raw_text, document)

    assert draft.skills == ["Python"]
    assert draft.personal_info.email is None
    assert draft.personal_info.city is None
    assert draft.personal_info.phone is None
    assert draft.experiences == []  # poste invente : la ligne incomplete est ecartee
    assert any("sans bloc source" in warning for warning in draft.warnings)


def test_a_date_with_the_wrong_month_is_not_supported_by_the_source():
    blocks = [("page", SimpleNamespace(text="Mars 2022"), cv_import_service._source_tokens("Mars 2022"))]

    assert cv_import_service._supporting_block("2022-03", blocks) is not None
    assert cv_import_service._supporting_block("2022-11", blocks) is None
    assert cv_import_service._supporting_block("2022", blocks) is not None


def test_arabic_values_are_matched_in_their_own_script():
    text = "مهندسة برمجيات في تونس"
    blocks = [("page", SimpleNamespace(text=text), cv_import_service._source_tokens(text))]

    assert cv_import_service._supporting_block("مهندسة برمجيات", blocks) is not None
    assert cv_import_service._supporting_block("طبيبة", blocks) is None


def test_explicitly_rejected_evidence_is_not_recovered_from_the_source(monkeypatch):
    document = _document_of("Camille Moreau")
    structured = {
        "personal_info": {"first_name": "Camille"},
        "field_evidence": {
            "$.personal_info.first_name": {"block_id": "p1:b01", "interpretation_confidence": 0.3},
        },
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    assert cv_import_service.build_draft(document.raw_text, document).personal_info.first_name is None


def test_evidence_is_remapped_after_incomplete_rows_and_pruned_after_validation(monkeypatch):
    block = ocr_service.OcrBlock(
        block_id="p1:b01",
        order=1,
        label="text",
        text="Développeuse — Acme — email illisible",
    )
    document = ocr_service.OcrDocument(
        engine="PaddleOCR",
        version="3.7.0",
        raw_text="[p1:b01|label=text]\nDéveloppeuse — Acme — email illisible",
        pages=(ocr_service.OcrPage(page_number=1, blocks=(block,)),),
    )
    structured = {
        "personal_info": {"email": "adresse illisible"},
        "experiences": [
            {"job_title": "Ligne incomplète"},
            {"job_title": "Développeuse", "company": "Acme"},
        ],
        "field_evidence": {
            "$.personal_info.email": {
                "block_id": "p1:b01",
                "interpretation_confidence": 0.95,
            },
            "$.experiences[1].job_title": {
                "block_id": "p1:b01",
                "interpretation_confidence": 0.95,
            },
            "$.experiences[1].company": {
                "block_id": "p1:b01",
                "interpretation_confidence": 0.95,
            },
        },
    }
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(ai_service, "parse_cv_text", lambda _raw: structured)

    draft = cv_import_service.build_draft(document.raw_text, document)

    assert [(row.job_title, row.company) for row in draft.experiences] == [("Développeuse", "Acme")]
    assert "$.experiences[0].job_title" in draft.field_evidence
    assert "$.experiences[0].company" in draft.field_evidence
    assert "$.experiences[1].job_title" not in draft.field_evidence
    assert draft.personal_info.email is None
    assert "$.personal_info.email" not in draft.field_evidence


def test_natural_enum_casing_and_accents_are_normalized(monkeypatch):
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(
        ai_service,
        "parse_cv_text",
        lambda _raw: {
            "experiences": [{"job_title": "Dev", "company": "Acme", "contract_type": "CDI"}],
            "skill_details": [{"name": "Python", "category": "Langage", "level": "Avancé"}],
            "languages": [{"name": "Français", "level": "Bilingue"}, {"name": "Anglais", "level": "C1"}],
            "target_experience_level": "Confirmé",
        },
    )

    draft = cv_import_service.build_draft("CV")

    assert draft.experiences[0].contract_type == "cdi"
    assert draft.skill_details[0].category == "langage"
    assert draft.skill_details[0].level == "avance"
    assert draft.languages[0].level == "bilingue"
    assert draft.languages[1].level == "C1"
    assert draft.target_experience_level == "confirme"


def test_truncated_or_semantically_invalid_ai_output_returns_unstructured_draft(monkeypatch):
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)
    monkeypatch.setattr(
        ai_service,
        "parse_cv_text",
        lambda _raw: (_ for _ in ()).throw(ai_service.AIResponseTruncatedError()),
    )
    truncated = cv_import_service.build_draft("texte complet")
    assert truncated.ai_structured is False
    assert truncated.personal_info.first_name is None
    assert any("tronquée" in warning for warning in truncated.warnings)

    monkeypatch.setattr(
        ai_service,
        "parse_cv_text",
        lambda _raw: {"personal_info": ["forme invalide"], "experiences": []},
    )
    malformed = cv_import_service.build_draft("texte complet")
    assert malformed.ai_structured is False
    assert any("invalide" in warning for warning in malformed.warnings)

    monkeypatch.setattr(
        ai_service,
        "parse_cv_text",
        lambda _raw: {"experiences": [{"job_title": "x" * 151, "company": "Acme"}]},
    )
    overlong = cv_import_service.build_draft("texte complet")
    assert overlong.ai_structured is False
    assert overlong.experiences == []


def test_truncated_provider_response_is_never_retried_as_partial_json(monkeypatch):
    calls = []

    class Message:
        content = '{"personal_info": {'

    class Choice:
        message = Message()
        finish_reason = "length"

    class Completions:
        def create(self, **kwargs):
            calls.append(kwargs)
            return type("Response", (), {"choices": [Choice()]})()

    from app.core.config import settings

    client = type("Client", (), {"chat": type("Chat", (), {"completions": Completions()})()})()
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODELS", "")
    monkeypatch.setattr(ai_service, "get_gemini_clients", lambda: (client,))
    with pytest.raises(ai_service.AIResponseTruncatedError):
        ai_service.parse_cv_text("CV")
    assert len(calls) == 1


def test_new_cv_fields_date_precision_and_nullable_language_survive_round_trip(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={"name": "CV importé"}).json()["id"]

    response = client.patch(
        f"/api/cv/{cv_id}",
        json={
            "age": 31,
            "region": "Île-de-France",
            "professional_objective": "Développer des services utiles.",
            "years_experience": 7,
            "target_job_title": "Lead développeuse",
        },
    )
    assert response.status_code == 200
    experience = {
        "job_title": "Développeuse",
        "company": "Acme",
        "start_date": "2020-05-01",
        "start_date_precision": "month",
        "end_date": "2023-01-01",
        "end_date_precision": "year",
    }
    assert client.put(f"/api/cv/{cv_id}/experiences", json=[experience]).status_code == 200
    assert client.put(
        f"/api/cv/{cv_id}/languages",
        json=[{"name": "Anglais", "level_scale": "descriptive", "level": None}],
    ).status_code == 200

    body = client.get(f"/api/cv/{cv_id}").json()
    assert body["age"] == 31
    assert body["region"] == "Île-de-France"
    assert body["professional_objective"] == "Développer des services utiles."
    assert body["years_experience"] == 7
    assert body["experiences"][0]["start_date_precision"] == "month"
    assert body["experiences"][0]["end_date_precision"] == "year"
    assert body["languages"][0]["level"] is None

    duplicate = client.post(f"/api/cv/{cv_id}/duplicate").json()
    assert duplicate["professional_objective"] == body["professional_objective"]
    assert duplicate["experiences"][0]["start_date_precision"] == "month"
    assert duplicate["languages"][0]["level"] is None
