"""Tests des quatre boutons d'amelioration : Design, Contenu, Forme, Audit."""

from datetime import date, timedelta
from unittest.mock import patch


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


def _seed(client, cv_id: int, **overrides) -> None:
    body = {
        "first_name": "Camille",
        "last_name": "Moreau",
        "email": "camille@example.com",
        "phone": "0612345678",
        "headline": "Developpeuse Backend",
        "city": "Lyon",
        "professional_summary": "Developpeuse backend  specialisee sur les API de facturation .",
    }
    body.update(overrides)
    client.patch("/api/cv/{0}".format(cv_id), json=body)


def _seed_experiences(client, cv_id: int, items=None) -> None:
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=items
        or [
            {
                "job_title": "Developpeuse Backend",
                "company": "Sofrecom",
                "description": "Participation au developpement de l'API  de facturation .",
                "missions": ["conception des endpoints", "Revue de code."],
                "start_date": "2022-01-01",
                "is_current": True,
            }
        ],
    )


# ==========================================================================
# Bouton 1 - Design
# ==========================================================================


def test_style_catalog_lists_palettes_fonts_and_layouts(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    body = client.get("/api/cv/{0}/style/catalog".format(cv_id)).json()

    assert len(body["palettes"]) == 10
    assert len(body["font_pairs"]) == 12
    assert {"outfit", "poppins"} <= {font["key"] for font in body["font_pairs"]}
    assert {layout["key"] for layout in body["layouts"]} == {
        "single",
        "two_column",
        "sidebar",
        "header_band",
    }
    assert {preset["key"] for preset in body["section_order_presets"]} == {
        "junior",
        "experienced",
        "reconversion",
    }


def test_style_catalog_only_exposes_toggles_the_rendering_actually_honours(client, valid_payload):
    """`DesignPanel` affiche une case a cocher par entree de `visual_toggles`
    (rendu generique) : une cle ici sans effet cote rendu est une fausse
    promesse (voir plan_modelcv.md, decouverte #1 - show_contact_icons,
    show_skill_bars, show_page_numbers et show_watermark n'etaient consultes
    par aucun layout React)."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    body = client.get("/api/cv/{0}/style/catalog".format(cv_id)).json()

    assert {toggle["key"] for toggle in body["visual_toggles"]} == {
        "show_photo",
        "show_section_dividers",
        "show_timeline",
    }


def test_catalog_flags_ats_risk_without_removing_the_option(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    body = client.get("/api/cv/{0}/style/catalog".format(cv_id)).json()
    sidebar = next(layout for layout in body["layouts"] if layout["key"] == "sidebar")

    # Signale comme risque, mais bien present : on informe, on ne bloque pas.
    assert sidebar["ats"] == "risk"
    assert body["layout_ats_warning"]


def test_style_update_applies_and_creates_a_version(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.patch(
        "/api/cv/{0}/style".format(cv_id),
        json={"design_settings": {"palette_key": "tech", "primary_color": "#0369A1", "layout": "two_column"}},
    )

    assert response.status_code == 200
    design = response.json()["design_settings"]
    assert design["palette_key"] == "tech"
    assert design["primary_color"] == "#0369A1"
    # `columns` reste aligne sur `layout`.
    assert design["columns"] == 2

    history = client.get("/api/cv/{0}/versions".format(cv_id)).json()
    assert history["can_undo"] is True
    assert history["versions"][0]["source"] == "design"


def test_style_update_is_partial_and_keeps_other_settings(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"palette_key": "tech"}})

    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"margins": "wide"}})

    design = client.get("/api/cv/{0}".format(cv_id)).json()["design_settings"]
    assert design["palette_key"] == "tech"
    assert design["margins"] == "wide"


def test_style_update_applies_a_section_order_preset(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.patch(
        "/api/cv/{0}/style".format(cv_id),
        json={"sections_order": ["summary", "education", "experiences", "skills", "languages"]},
    )

    assert response.json()["sections_order"][1] == "education"


def test_style_change_is_undoable(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"palette_key": "bordeaux"}})

    restored = client.post("/api/cv/{0}/undo".format(cv_id)).json()

    assert restored["design_settings"].get("palette_key") is None


def test_contrast_check_flags_a_low_contrast_colour(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    faint = client.get("/api/cv/{0}/style/contrast".format(cv_id), params={"color": "#EEEEEE"}).json()
    strong = client.get("/api/cv/{0}/style/contrast".format(cv_id), params={"color": "#1E3A5F"}).json()

    assert faint["passes"] is False
    assert faint["suggestion"] is not None
    assert strong["passes"] is True


def test_contrast_check_rejects_a_malformed_colour(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    assert client.get("/api/cv/{0}/style/contrast".format(cv_id), params={"color": "bleu"}).status_code == 422


# ==========================================================================
# Bouton 2 - Contenu
# ==========================================================================


def test_content_catalog_exposes_labels_but_never_prompt_fragments(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed_experiences(client, cv_id)

    body = client.get("/api/cv/{0}/options/content".format(cv_id)).json()

    keys = {option["key"] for group in body["groups"] for option in group["options"]}
    assert "action_verbs" in keys
    assert "achievements" in keys
    # Les fragments de consigne ne doivent jamais sortir du serveur.
    for group in body["groups"]:
        for option in group["options"]:
            assert "fragment" not in option
    # Les experiences sont listees pour permettre un ciblage individuel.
    assert body["experiences"][0]["label"] == "Developpeuse Backend — Sofrecom"


def test_improve_content_returns_validated_proposals(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    fake = (
        [
            {
                "id": "ai_1",
                "target": "experience:0.description",
                "before": "Participation au developpement de l'API  de facturation .",
                "after": "Concu et deploye l'API de facturation.",
                "reason": "Verbe d'action en tete.",
                "auto_applicable": False,
            }
        ],
        [{"target": "experience:0", "question": "Combien d'utilisateurs cette API servait-elle ?"}],
    )

    with patch("app.services.ai.service.is_configured", return_value=True), patch("app.services.ai.service.improve", return_value=fake):
        response = client.post(
            "/api/cv/{0}/improve/content".format(cv_id),
            json={"sections": ["experiences"], "options": ["action_verbs"], "intensity": "moderate"},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["proposals"][0]["blocked"] is False
    assert body["proposals"][0]["section_label"].startswith("Expérience")
    assert body["missing_info"][0]["question"].startswith("Combien")


def test_improve_content_blocks_an_invented_figure(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    fake = (
        [
            {
                "id": "ai_1",
                "target": "experience:0.description",
                "before": "Participation au developpement de l'API  de facturation .",
                "after": "Concu l'API de facturation utilisee par 3 equipes.",
                "reason": "Realisation chiffree.",
                "auto_applicable": False,
            }
        ],
        [],
    )

    with patch("app.services.ai.service.is_configured", return_value=True), patch("app.services.ai.service.improve", return_value=fake):
        body = client.post(
            "/api/cv/{0}/improve/content".format(cv_id),
            json={"sections": ["experiences"], "options": ["achievements"]},
        ).json()

    assert body["proposals"][0]["blocked"] is True
    assert "3" in body["proposals"][0]["blocked_reasons"][0]


def test_improve_content_reports_ai_outage(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    from app.services.ai import service as ai_service

    with patch("app.services.ai.service.is_configured", return_value=True), patch(
        "app.services.ai.service.improve", side_effect=ai_service.AIServiceUnavailableError("indisponible")
    ) as improve:
        response = client.post(
            "/api/cv/{0}/improve/content".format(cv_id),
            json={"sections": ["summary"], "options": ["summary"]},
        )

    assert response.status_code == 503
    improve.assert_called_once()


def test_improve_content_leaves_the_cv_untouched(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)
    before = client.get("/api/cv/{0}".format(cv_id)).json()["experiences"][0]["description"]

    fake = ([{"id": "ai_1", "target": "experience:0.description", "before": before, "after": "Autre texte."}], [])
    with patch("app.services.ai.service.is_configured", return_value=True), patch("app.services.ai.service.improve", return_value=fake):
        response = client.post(
            "/api/cv/{0}/improve/content".format(cv_id),
            json={"sections": ["experiences"], "options": ["action_verbs"]},
        )

    assert response.status_code == 200
    after = client.get("/api/cv/{0}".format(cv_id)).json()["experiences"][0]["description"]
    assert after == before
    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"] == []


# ==========================================================================
# Bouton 3 - Forme
# ==========================================================================


def test_form_catalog_marks_deterministic_options(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    body = client.get("/api/cv/{0}/options/form".format(cv_id)).json()

    by_key = {option["key"]: option for group in body["groups"] for option in group["options"]}
    assert by_key["spacing"]["deterministic"] is True
    assert by_key["passive_voice"]["deterministic"] is False


def test_form_deterministic_pass_fixes_spacing_without_ai(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=([], [])):
        body = client.post(
            "/api/cv/{0}/improve/form".format(cv_id),
            json={"sections": ["summary", "experiences"], "options": ["spacing"]},
        ).json()

    assert body["deterministic_count"] >= 1
    correction = next(p for p in body["proposals"] if p["target"] == "summary")
    assert correction["auto_applicable"] is True
    assert correction["after"] == "Developpeuse backend specialisee sur les API de facturation."


def test_form_harmonizes_bullet_punctuation(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    with patch("app.services.ai.service.improve", return_value=([], [])):
        body = client.post(
            "/api/cv/{0}/improve/form".format(cv_id),
            json={"sections": ["experiences"], "options": ["bullet_punctuation", "capitalization"]},
        ).json()

    bullets = next(p for p in body["proposals"] if p["target"] == "experience:0.missions")
    # "conception des endpoints" (sans point, minuscule) s'aligne sur
    # "Revue de code." (avec point, majuscule).
    assert bullets["after"] == ["Conception des endpoints.", "Revue de code."]


def test_form_degrades_gracefully_when_ai_is_down(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    from app.services.ai import service as ai_service

    with patch(
        "app.services.ai.service.improve", side_effect=ai_service.AIServiceUnavailableError("indisponible")
    ):
        response = client.post(
            "/api/cv/{0}/improve/form".format(cv_id),
            json={"sections": ["summary"], "options": ["spacing", "passive_voice"]},
        )

    body = response.json()
    assert response.status_code == 200
    assert body["ai_available"] is False
    # Les corrections deterministes sont quand meme rendues.
    assert body["deterministic_count"] >= 1


def test_form_fails_when_ai_is_down_and_nothing_deterministic_applies(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id, professional_summary="Un resume deja parfaitement propre.")

    from app.services.ai import service as ai_service

    with patch(
        "app.services.ai.service.improve", side_effect=ai_service.AIServiceUnavailableError("indisponible")
    ):
        response = client.post(
            "/api/cv/{0}/improve/form".format(cv_id),
            json={"sections": ["summary"], "options": ["passive_voice"]},
        )

    assert response.status_code == 503


# ==========================================================================
# Bouton 4 - Erreurs eliminatoires
# ==========================================================================


def test_audit_scores_a_complete_cv_higher_than_an_empty_one(client, valid_payload):
    _register_and_login(client, valid_payload)
    empty_id = _create_cv(client)
    full_id = _create_cv(client)
    _seed(client, full_id)
    _seed_experiences(client, full_id)

    empty = client.get("/api/cv/{0}/audit".format(empty_id)).json()
    full = client.get("/api/cv/{0}/audit".format(full_id)).json()

    assert full["score"] > empty["score"]
    assert set(empty["counts"]) == {"blocking", "important", "minor"}


def test_audit_is_deterministic(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    first = client.get("/api/cv/{0}/audit".format(cv_id)).json()
    second = client.get("/api/cv/{0}/audit".format(cv_id)).json()

    assert first["score"] == second["score"]
    assert [issue["id"] for issue in first["issues"]] == [issue["id"] for issue in second["issues"]]


def test_audit_detects_two_current_positions(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(
        client,
        cv_id,
        [
            {"job_title": "Dev", "company": "Sofrecom", "is_current": True, "start_date": "2023-04-01"},
            {"job_title": "Dev", "company": "Talan", "is_current": True, "start_date": "2024-01-01"},
        ],
    )

    issues = client.get("/api/cv/{0}/audit".format(cv_id)).json()["issues"]
    issue = next(item for item in issues if item["id"] == "multiple-current")

    assert issue["severity"] == "blocking"
    assert issue["fix_mode"] == "choice"
    assert len(issue["fix"]["options"]) == 2


def test_audit_detects_reversed_and_future_dates(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    future = (date.today() + timedelta(days=400)).isoformat()
    _seed_experiences(
        client,
        cv_id,
        [{"job_title": "Dev", "company": "Sofrecom", "start_date": future, "is_current": False}],
    )

    ids = {issue["id"] for issue in client.get("/api/cv/{0}/audit".format(cv_id)).json()["issues"]}

    assert "date-future:0:début" in ids


def test_audit_flags_a_gap_between_experiences(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(
        client,
        cv_id,
        [
            {"job_title": "Dev", "company": "Alpha", "start_date": "2019-01-01", "end_date": "2020-01-01"},
            {"job_title": "Dev", "company": "Beta", "start_date": "2022-06-01", "end_date": "2023-01-01"},
        ],
    )

    ids = {issue["id"] for issue in client.get("/api/cv/{0}/audit".format(cv_id)).json()["issues"]}

    assert "gap:0:1" in ids


def test_audit_country_rules_change_the_verdict_on_a_photo(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    # Simule une photo deja televersee.
    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"show_photo": True}})

    us = client.get("/api/cv/{0}/audit".format(cv_id), params={"country": "US"}).json()
    de = client.get("/api/cv/{0}/audit".format(cv_id), params={"country": "DE"}).json()

    assert us["country_label"] == "États-Unis"
    # Sans photo reelle : les États-Unis ne signalent rien, l'Allemagne signale l'absence.
    assert any(issue["id"] == "risk:photo" for issue in de["issues"])


def test_audit_remembers_the_chosen_country(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    client.get("/api/cv/{0}/audit".format(cv_id), params={"country": "UK"})
    again = client.get("/api/cv/{0}/audit".format(cv_id)).json()

    assert again["country"] == "UK"


def test_audit_rejects_an_unknown_country(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    assert client.get("/api/cv/{0}/audit".format(cv_id), params={"country": "ZZ"}).status_code == 422


def test_audit_flags_a_multi_column_layout_as_ats_risk(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"layout": "sidebar"}})

    issues = client.get("/api/cv/{0}/audit".format(cv_id)).json()["issues"]
    issue = next(item for item in issues if item["id"] == "ats-layout")

    assert issue["fix_mode"] == "redirect"
    assert issue["fix"]["panel"] == "design"


def test_audit_announces_that_spellcheck_is_unavailable(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    assert client.get("/api/cv/{0}/audit".format(cv_id)).json()["spellcheck_available"] is False


def test_audit_fix_returns_proposals_without_writing(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    before = client.get("/api/cv/{0}".format(cv_id)).json()["professional_summary"]

    response = client.post("/api/cv/{0}/audit/fix".format(cv_id), json={"issue_ids": ["typo:summary"]})

    body = response.json()
    assert response.status_code == 200
    assert body["proposals"][0]["auto_applicable"] is True
    assert body["proposals"][0]["blocked"] is False
    # Rien n'a ete ecrit : l'application passe par /proposals/apply.
    assert client.get("/api/cv/{0}".format(cv_id)).json()["professional_summary"] == before


def test_audit_fix_proposals_flow_through_the_common_apply_path(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    proposals = client.post(
        "/api/cv/{0}/audit/fix".format(cv_id), json={"issue_ids": ["typo:summary"]}
    ).json()["proposals"]

    applied = client.post(
        "/api/cv/{0}/proposals/apply".format(cv_id),
        json={
            "proposals": proposals,
            "proposal_ids": [proposals[0]["id"]],
            "source": "fixes",
        },
    ).json()

    assert len(applied["applied"]) == 1
    summary = client.get("/api/cv/{0}".format(cv_id)).json()["professional_summary"]
    assert summary == "Developpeuse backend specialisee sur les API de facturation."
    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["versions"][0]["source"] == "fixes"


# ==========================================================================
# Bouton 3 - Analyse fusionnee (Audit + ATS)
# ==========================================================================


def test_audit_exposes_eight_sub_scores(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)
    _seed_experiences(client, cv_id)

    sub_scores = client.get("/api/cv/{0}/audit".format(cv_id)).json()["sub_scores"]

    assert set(sub_scores) == {
        "structure",
        "ats",
        "redaction",
        "impact",
        "skills",
        "clarity",
        "relevance",
        "personalization",
    }


def test_audit_without_job_description_leaves_relevance_unevaluated(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    sub_scores = client.get("/api/cv/{0}/audit".format(cv_id)).json()["sub_scores"]

    assert sub_scores["relevance"]["value"] is None
    assert sub_scores["personalization"]["value"] is None
    assert sub_scores["relevance"]["unavailable_reason"]


def test_audit_with_job_description_evaluates_relevance_and_keywords(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id, professional_summary="Développeuse backend spécialisée Python et Django.")

    body = client.get(
        "/api/cv/{0}/audit".format(cv_id), params={"job_description": "Recherche développeuse Python Django"}
    ).json()

    assert body["sub_scores"]["relevance"]["value"] is not None
    assert "python" in body["matched_keywords"]


# ==========================================================================
# Boutons 2 et 4 - Adapter a une offre / Personnaliser
# ==========================================================================


def test_improve_content_with_only_a_job_description_reaches_the_model(client, valid_payload, monkeypatch):
    """Regression : avant le correctif, `improve()` renvoyait ([], []) sans appeler le
    modele des lors qu'aucune option n'etait cochee, meme avec une offre a comparer."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    from app.services.ai import service as ai_service

    calls = []

    def fake_complete(system_prompt, user_content, max_tokens=1024, temperature=0.7):
        calls.append(system_prompt)
        return '{"proposals":[],"missing_info":[]}', "fake-model"

    monkeypatch.setattr(ai_service, "_complete_with_model", fake_complete)
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)

    response = client.post(
        "/api/cv/{0}/improve/content".format(cv_id),
        json={"sections": ["summary"], "options": [], "job_description": "Poste de développeuse Python."},
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert "développeuse Python" in calls[0]


def test_improve_content_with_only_a_free_note_reaches_the_model(client, valid_payload, monkeypatch):
    """Meme regression que ci-dessus, pour le bouton Personnaliser (`free_note` seul)."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _seed(client, cv_id)

    from app.services.ai import service as ai_service

    calls = []

    def fake_complete(system_prompt, user_content, max_tokens=1024, temperature=0.7):
        calls.append(system_prompt)
        return '{"proposals":[],"missing_info":[]}', "fake-model"

    monkeypatch.setattr(ai_service, "_complete_with_model", fake_complete)
    monkeypatch.setattr(ai_service, "is_configured", lambda: True)

    response = client.post(
        "/api/cv/{0}/improve/content".format(cv_id),
        json={"sections": ["summary"], "options": [], "free_note": "Rends mon CV plus percutant."},
    )

    assert response.status_code == 200
    assert len(calls) == 1
    assert "Rends mon CV plus percutant." in calls[0]


def test_improve_routes_require_ownership(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.post("/api/auth/logout")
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

    assert client.get("/api/cv/{0}/audit".format(cv_id)).status_code == 404
    assert client.get("/api/cv/{0}/style/catalog".format(cv_id)).status_code == 404
    assert client.patch("/api/cv/{0}/style".format(cv_id), json={}).status_code == 404
