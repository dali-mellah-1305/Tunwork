"""Tests de la bibliotheque de modeles de CV (etape "Choisir le modele").

Voir plan4.md §10.1 pour la correspondance avec les scenarios produit.
"""

from app.models_mongo.cv import DEFAULT_TEMPLATE_ID

SECOND_USER_PAYLOAD = {
    "full_name": "Autre Personne",
    "email": "autre@example.com",
    "password": "MotDePasse123",
    "password_confirm": "MotDePasse123",
    "accept_terms": True,
}


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


# --------------------------------------------------------------------------
# Catalogue
# --------------------------------------------------------------------------


def test_list_templates_requires_authentication(client):
    response = client.get("/api/cv-templates")

    assert response.status_code == 401


def test_list_templates_returns_union_of_seventeen_active(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.get("/api/cv-templates")

    assert response.status_code == 200
    templates = response.json()
    assert len(templates) == 17
    assert all(template["active"] for template in templates)

    families = [template["family"] for template in templates]
    assert families.count("executive") == 3
    assert families.count("ats_canadian") == 3
    assert families.count("europass") == 3
    assert families.count("cavi") == 8

    orders = [template["display_order"] for template in templates]
    assert orders == sorted(orders)

    # Aucun modele n'expose le preset applique cote serveur (detail d'implementation).
    assert all("design_preset" not in template for template in templates)


def test_ats_canadian_templates_never_allow_photo(client, valid_payload):
    _register_and_login(client, valid_payload)

    templates = client.get("/api/cv-templates").json()
    ats_templates = [t for t in templates if t["family"] == "ats_canadian"]

    assert len(ats_templates) == 3
    assert all(t["photo_allowed"] is False for t in ats_templates)
    assert all(t["ats_level"] == "safe" for t in ats_templates)
    assert all(t["columns"] == 1 for t in ats_templates)


# --------------------------------------------------------------------------
# Classification par public vise (categories de l'etape de selection)
# --------------------------------------------------------------------------


def test_every_template_declares_its_audiences(client, valid_payload):
    """Un modele sans public serait invisible des qu'une categorie est choisie."""
    _register_and_login(client, valid_payload)

    templates = client.get("/api/cv-templates").json()

    for template in templates:
        assert template["audiences"], template["id"]
        assert len(template["audience_labels"]) == len(template["audiences"])
        assert template["audience_groups"], template["id"]


def test_audience_groups_endpoint_exposes_the_two_categories(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.get("/api/cv-templates/audience-groups")

    assert response.status_code == 200
    groups = response.json()
    assert [group["id"] for group in groups] == ["early_career", "experienced"]
    # Libelles produit ; les ids historiques ci-dessus ne changent pas (voir
    # plan_modelcv.md §7.2), seule leur signification affichee est renommee.
    assert groups[0]["label"] == "CV Étudiant"
    assert groups[1]["label"] == "CV Professionnel"
    assert groups[0]["audience_kind"] == "student"
    assert groups[1]["audience_kind"] == "professional"
    assert all(group["audience_labels"] for group in groups)


def test_audience_groups_endpoint_requires_authentication(client):
    assert client.get("/api/cv-templates/audience-groups").status_code == 401


def test_each_category_selects_a_real_subset_of_the_catalog(client, valid_payload):
    """Les deux filtres doivent reellement partitionner la bibliotheque : une
    categorie qui renverrait les 9 modeles ne rendrait aucun service."""
    _register_and_login(client, valid_payload)
    templates = client.get("/api/cv-templates").json()

    early = [t["id"] for t in templates if "early_career" in t["audience_groups"]]
    experienced = [t["id"] for t in templates if "experienced" in t["audience_groups"]]

    assert 0 < len(early) < len(templates)
    assert 0 < len(experienced) < len(templates)
    # Aucun modele orphelin : chacun est proposé dans au moins une categorie.
    assert set(early) | set(experienced) == {t["id"] for t in templates}


def test_student_category_excludes_the_senior_oriented_templates(client, valid_payload):
    _register_and_login(client, valid_payload)
    templates = client.get("/api/cv-templates").json()

    early_ids = [t["id"] for t in templates if "early_career" in t["audience_groups"]]

    assert "europass_classic" in early_ids
    assert "ats_canadian_minimal" in early_ids
    assert "executive_premium" not in early_ids
    assert "europass_compact" not in early_ids


def test_expert_category_excludes_the_student_oriented_templates(client, valid_payload):
    _register_and_login(client, valid_payload)
    templates = client.get("/api/cv-templates").json()

    experienced_ids = [t["id"] for t in templates if "experienced" in t["audience_groups"]]

    assert "executive_premium" in experienced_ids
    assert "ats_canadian_classic" in experienced_ids
    assert "europass_classic" not in experienced_ids
    assert "ats_canadian_minimal" not in experienced_ids


# --------------------------------------------------------------------------
# Apercu d'un modele (dry-run)
# --------------------------------------------------------------------------


def test_style_preview_returns_the_settings_the_template_would_apply(client, valid_payload):
    """Cas 3 de la specification : l'apercu doit montrer le VRAI design du
    modele, pas le gabarit habille des reglages courants du CV."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    # Reglages courants volontairement eloignes du modele prévisualisé.
    client.patch(
        "/api/cv/{0}/style".format(cv_id),
        json={"template_id": "ats_canadian_classic"},
    )

    response = client.get(
        "/api/cv/{0}/style/preview".format(cv_id), params={"template_id": "executive_modern"}
    )

    assert response.status_code == 200
    design = response.json()
    assert design["layout"] == "sidebar"
    assert design["show_timeline"] is True
    assert design["primary_color"] == "#0F766E"


def test_style_preview_matches_exactly_what_selecting_the_template_writes(client, valid_payload):
    """L'invariant central : "Modèle sélectionné = Aperçu". L'apercu et
    l'ecriture passent par la meme fusion, ce test le verrouille."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"design_settings": {"body_size_pt": 10.5}})

    previewed = client.get(
        "/api/cv/{0}/style/preview".format(cv_id), params={"template_id": "europass_modern"}
    ).json()
    applied = client.patch(
        "/api/cv/{0}/style".format(cv_id), json={"template_id": "europass_modern"}
    ).json()["design_settings"]

    assert previewed == applied
    # Les reglages fins du candidat que le preset ne redefinit pas survivent
    # a l'apercu comme a la selection.
    assert previewed["body_size_pt"] == 10.5


def test_style_preview_writes_nothing(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    before = client.get("/api/cv/{0}".format(cv_id)).json()

    client.get("/api/cv/{0}/style/preview".format(cv_id), params={"template_id": "executive_premium"})

    after = client.get("/api/cv/{0}".format(cv_id)).json()
    assert after["template_id"] == before["template_id"]
    assert after["design_settings"] == before["design_settings"]
    # Un apercu ne doit pas polluer l'historique des versions.
    assert client.get("/api/cv/{0}/versions".format(cv_id)).json()["can_undo"] is False


def test_style_preview_with_unknown_template_is_rejected(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.get(
        "/api/cv/{0}/style/preview".format(cv_id), params={"template_id": "does-not-exist"}
    )

    assert response.status_code == 422


def test_style_preview_is_scoped_to_the_owner(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.get(
        "/api/cv/{0}/style/preview".format(cv_id), params={"template_id": "executive_classic"}
    )

    assert response.status_code == 404


# --------------------------------------------------------------------------
# Modele par defaut / compatibilite CV existants
# --------------------------------------------------------------------------


def test_create_cv_sets_default_template(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.post("/api/cv", json={})

    assert response.status_code == 201
    assert response.json()["template_id"] == DEFAULT_TEMPLATE_ID


def test_legacy_cv_without_template_id_reads_with_default(client, db_session, valid_payload):
    """CV cree avant l'introduction de la bibliotheque de modeles (cas 6 du plan)."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    db_session.cvs.update_one({"_id": cv_id}, {"$unset": {"template_id": ""}})

    response = client.get("/api/cv/{0}".format(cv_id))

    assert response.status_code == 200
    assert response.json()["template_id"] == DEFAULT_TEMPLATE_ID


# --------------------------------------------------------------------------
# Choix / changement de modele
# --------------------------------------------------------------------------


def test_patch_style_with_template_id_applies_preset(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "ats_canadian_classic"})

    assert response.status_code == 200
    body = response.json()
    assert body["template_id"] == "ats_canadian_classic"
    assert body["design_settings"]["layout"] == "single"
    assert body["design_settings"]["columns"] == 1
    assert body["design_settings"]["show_photo"] is False

    history = client.get("/api/cv/{0}/versions".format(cv_id)).json()
    assert history["can_undo"] is True
    assert history["versions"][0]["source"] == "design"


def test_patch_style_explicit_design_settings_override_the_preset(client, valid_payload):
    """Le preset du modele pose une base ; un `design_settings` fourni dans la
    meme requete l'affine plutot que de s'y perdre (plan4.md §8.3)."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.patch(
        "/api/cv/{0}/style".format(cv_id),
        json={"template_id": "executive_classic", "design_settings": {"primary_color": "#123456"}},
    )

    design = response.json()["design_settings"]
    assert design["layout"] == "two_column"  # vient du preset
    assert design["primary_color"] == "#123456"  # ecrase par le reglage explicite


def test_patch_style_with_unknown_template_id_is_rejected(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "does-not-exist"})

    assert response.status_code == 422


def test_change_template_preserves_all_cv_data(client, db_session, valid_payload):
    """Cas 4 et 12 du plan : seule la presentation change, aucune donnee n'est perdue."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    db_session.cvs.update_one({"_id": cv_id}, {"$set": {"photo_url": "/uploads/photo.jpg"}})

    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[{"job_title": "Ingénieure", "company": "Acme", "is_current": True}],
    )
    client.put(
        "/api/cv/{0}/education".format(cv_id),
        json=[{"degree": "Master Informatique", "institution": "Université X"}],
    )
    client.put("/api/cv/{0}/skills".format(cv_id), json=[{"name": "Python", "category": "technique"}])
    client.put(
        "/api/cv/{0}/languages".format(cv_id),
        json=[{"name": "Anglais", "level_scale": "cecrl", "level": "C1"}],
    )

    client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "executive_modern"})
    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "ats_canadian_classic"})

    body = response.json()
    assert body["template_id"] == "ats_canadian_classic"
    assert body["photo_url"] == "/uploads/photo.jpg"
    assert len(body["experiences"]) == 1
    assert body["experiences"][0]["company"] == "Acme"
    assert len(body["education_entries"]) == 1
    assert len(body["skills"]) == 1
    assert len(body["languages"]) == 1


# --------------------------------------------------------------------------
# Recommandation
# --------------------------------------------------------------------------


def test_recommendation_for_canada_targets_ats_family(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}".format(cv_id), json={"country_profile": "CA"})

    response = client.get("/api/cv-templates/recommendation", params={"cv_id": cv_id})

    assert response.status_code == 200
    body = response.json()
    assert body["template"]["family"] == "ats_canadian"


def test_recommendation_for_france_targets_europass_family(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}".format(cv_id), json={"country_profile": "FR"})

    response = client.get("/api/cv-templates/recommendation", params={"cv_id": cv_id})

    assert response.json()["template"]["family"] == "europass"


def test_recommendation_for_senior_tunisian_profile_targets_premium(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch(
        "/api/cv/{0}".format(cv_id),
        json={"country_profile": "TN", "target_experience_level": "senior"},
    )

    response = client.get("/api/cv-templates/recommendation", params={"cv_id": cv_id})

    body = response.json()
    assert body["template"]["family"] == "executive"
    assert body["template"]["id"] == "executive_premium"


def test_recommendation_does_not_restrict_the_actual_choice(client, valid_payload):
    """La recommandation est indicative : rien n'empeche de choisir un autre modele."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}".format(cv_id), json={"country_profile": "CA"})

    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "executive_premium"})

    assert response.json()["template_id"] == "executive_premium"


# --------------------------------------------------------------------------
# Modele desactive (override admin)
# --------------------------------------------------------------------------


def test_inactive_template_is_excluded_from_the_catalog_but_stays_readable(client, db_session, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "executive_premium"})
    db_session.cv_template_overrides.update_one(
        {"_id": "executive_premium"}, {"$set": {"active": False}}, upsert=True
    )

    default_listing = client.get("/api/cv-templates").json()
    assert "executive_premium" not in [t["id"] for t in default_listing]

    scoped_listing = client.get("/api/cv-templates", params={"include_id": "executive_premium"}).json()
    assert "executive_premium" in [t["id"] for t in scoped_listing]

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["template_id"] == "executive_premium"


def test_patch_style_rejects_a_deactivated_template(client, db_session, valid_payload):
    """M21/§14.6 : un lien d'apercu perime (ou une requete rejouee) ne doit
    pas pouvoir reactiver de fait un modele retire du catalogue."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    db_session.cv_template_overrides.update_one(
        {"_id": "executive_premium"}, {"$set": {"active": False}}, upsert=True
    )

    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "executive_premium"})

    assert response.status_code == 422
    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["template_id"] != "executive_premium"


def test_patch_style_still_accepts_a_previously_deactivated_then_reactivated_template(
    client, db_session, valid_payload
):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    db_session.cv_template_overrides.update_one(
        {"_id": "executive_premium"}, {"$set": {"active": False}}, upsert=True
    )
    db_session.cv_template_overrides.update_one(
        {"_id": "executive_premium"}, {"$set": {"active": True}}, upsert=True
    )

    response = client.patch("/api/cv/{0}/style".format(cv_id), json={"template_id": "executive_premium"})

    assert response.status_code == 200
    assert response.json()["template_id"] == "executive_premium"


def test_recommendation_is_withheld_when_the_matching_template_is_deactivated(client, db_session, valid_payload):
    """La recommandation ne doit jamais pointer vers un id que le candidat ne
    peut plus effectivement choisir dans la bibliotheque (cf. M21)."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    client.patch("/api/cv/{0}".format(cv_id), json={"country_profile": "CA"})
    db_session.cv_template_overrides.update_one(
        {"_id": "ats_canadian_classic"}, {"$set": {"active": False}}, upsert=True
    )

    response = client.get("/api/cv-templates/recommendation", params={"cv_id": cv_id})

    assert response.status_code == 200
    assert response.json() is None
