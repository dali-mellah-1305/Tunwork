"""Tests d'integration des endpoints de remplacement en masse des sections."""

SECOND_USER_PAYLOAD = {
    "full_name": "Nadia Lefevre",
    "email": "nadia@example.com",
    "password": "AutreMotDePasse1",
    "password_confirm": "AutreMotDePasse1",
    "accept_terms": True,
}


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


# --------------------------------------------------------------------------
# Experiences
# --------------------------------------------------------------------------


def test_replace_experiences_creates_ordered_rows(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [
        {"job_title": "Développeuse", "company": "Acme", "is_current": True},
        {"job_title": "Stagiaire", "company": "Beta", "start_date": "2020-01-01", "end_date": "2020-06-01"},
    ]
    response = client.put("/api/cv/{0}/experiences".format(cv_id), json=payload)

    assert response.status_code == 200
    body = response.json()
    assert [item["job_title"] for item in body] == ["Développeuse", "Stagiaire"]
    assert [item["order_index"] for item in body] == [0, 1]

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert len(cv["experiences"]) == 2


def test_replace_experiences_reorders_by_resending_array(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    first = [
        {"job_title": "A", "company": "Acme"},
        {"job_title": "B", "company": "Beta"},
    ]
    client.put("/api/cv/{0}/experiences".format(cv_id), json=first)

    reordered = [first[1], first[0]]
    response = client.put("/api/cv/{0}/experiences".format(cv_id), json=reordered)

    assert response.status_code == 200
    assert [item["job_title"] for item in response.json()] == ["B", "A"]


def test_replace_experiences_rejects_current_with_end_date(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [{"job_title": "A", "company": "Acme", "is_current": True, "end_date": "2020-01-01"}]
    response = client.put("/api/cv/{0}/experiences".format(cv_id), json=payload)

    assert response.status_code == 422


def test_replace_experiences_rejects_end_before_start(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [
        {"job_title": "A", "company": "Acme", "start_date": "2020-06-01", "end_date": "2020-01-01"}
    ]
    response = client.put("/api/cv/{0}/experiences".format(cv_id), json=payload)

    assert response.status_code == 422


def test_replace_experiences_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.put(
        "/api/cv/{0}/experiences".format(cv_id), json=[{"job_title": "A", "company": "Acme"}]
    )

    assert response.status_code == 404


def test_replace_experiences_touches_cv_updated_at(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    before = client.get("/api/cv/{0}".format(cv_id)).json()["updated_at"]

    client.put("/api/cv/{0}/experiences".format(cv_id), json=[{"job_title": "A", "company": "Acme"}])

    after = client.get("/api/cv/{0}".format(cv_id)).json()["updated_at"]
    assert after >= before


# --------------------------------------------------------------------------
# Formations, competences, langues, certifications, projets
# --------------------------------------------------------------------------


def test_replace_education(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [{"degree": "Master Informatique", "institution": "Universite Paris"}]
    response = client.put("/api/cv/{0}/education".format(cv_id), json=payload)

    assert response.status_code == 200
    assert response.json()[0]["degree"] == "Master Informatique"


def test_replace_skills_validates_category(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.put(
        "/api/cv/{0}/skills".format(cv_id), json=[{"name": "Python", "category": "invalide"}]
    )

    assert response.status_code == 422


def test_replace_skills_success(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [
        {"name": "Python", "category": "technique", "level": "avance"},
        {"name": "Leadership", "category": "soft_skills"},
    ]
    response = client.put("/api/cv/{0}/skills".format(cv_id), json=payload)

    assert response.status_code == 200
    assert len(response.json()) == 2


def test_replace_languages_success(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [{"name": "Anglais", "level_scale": "cecrl", "level": "C1"}]
    response = client.put("/api/cv/{0}/languages".format(cv_id), json=payload)

    assert response.status_code == 200
    assert response.json()[0]["level"] == "C1"


def test_replace_certifications_validates_url(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [{"name": "AWS Certified", "url": "pas-une-url"}]
    response = client.put("/api/cv/{0}/certifications".format(cv_id), json=payload)

    assert response.status_code == 422


def test_replace_projects_success(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [{"name": "App mobile", "technologies": ["React Native"]}]
    response = client.put("/api/cv/{0}/projects".format(cv_id), json=payload)

    assert response.status_code == 200
    assert response.json()[0]["technologies"] == ["React Native"]


# --------------------------------------------------------------------------
# Sections personnalisees (imbriquees)
# --------------------------------------------------------------------------


def test_replace_custom_sections_with_entries(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    payload = [
        {
            "kind": "benevolat",
            "title": "Bénévolat",
            "entries": [{"title": "Croix-Rouge", "description": "Maraudes hebdomadaires"}],
        },
        {"kind": "interets", "title": "Centres d'intérêt", "entries": [{"title": "Escalade"}, {"title": "Photo"}]},
    ]
    response = client.put("/api/cv/{0}/custom-sections".format(cv_id), json=payload)

    assert response.status_code == 200
    body = response.json()
    assert body[0]["entries"][0]["title"] == "Croix-Rouge"
    assert len(body[1]["entries"]) == 2


def test_replace_custom_sections_removes_previous_entries(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    first = [{"kind": "interets", "title": "Loisirs", "entries": [{"title": "Escalade"}, {"title": "Photo"}]}]
    client.put("/api/cv/{0}/custom-sections".format(cv_id), json=first)

    second = [{"kind": "interets", "title": "Loisirs", "entries": [{"title": "Lecture"}]}]
    response = client.put("/api/cv/{0}/custom-sections".format(cv_id), json=second)

    assert response.status_code == 200
    entries = response.json()[0]["entries"]
    assert len(entries) == 1
    assert entries[0]["title"] == "Lecture"


def test_replace_custom_sections_invalid_kind_returns_422(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)

    response = client.put(
        "/api/cv/{0}/custom-sections".format(cv_id),
        json=[{"kind": "invalide", "title": "X", "entries": []}],
    )

    assert response.status_code == 422
