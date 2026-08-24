"""Tests d'integration de l'analyse ATS."""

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


def test_ats_analysis_requires_authentication(client):
    response = client.post("/api/cv/1/ats-analysis", json={})
    assert response.status_code == 401


def test_ats_analysis_flags_missing_sections_on_empty_cv(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post("/api/cv/{0}/ats-analysis".format(cv_id), json={})

    assert response.status_code == 200
    body = response.json()
    assert body["score"] < 50
    assert "Coordonnées de contact" in body["missing_sections"]
    assert "Expériences professionnelles" in body["missing_sections"]
    assert len(body["recommendations"]) > 0


def test_ats_analysis_detects_quantified_results(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[
            {
                "job_title": "Développeuse",
                "company": "Acme",
                "description": "Amélioration des performances de 35% sur le principal service.",
            }
        ],
    )

    response = client.post("/api/cv/{0}/ats-analysis".format(cv_id), json={})

    assert response.status_code == 200
    assert response.json()["has_quantified_results"] is True


def test_ats_analysis_flags_missing_quantified_results(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[{"job_title": "Développeuse", "company": "Acme", "description": "Développement web."}],
    )

    response = client.post("/api/cv/{0}/ats-analysis".format(cv_id), json={})

    assert response.status_code == 200
    assert response.json()["has_quantified_results"] is False


def test_ats_analysis_with_job_description_returns_keyword_match(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(
        "/api/cv/{0}/skills".format(cv_id),
        json=[{"name": "Python", "category": "technique"}, {"name": "Django", "category": "technique"}],
    )

    response = client.post(
        "/api/cv/{0}/ats-analysis".format(cv_id),
        json={"job_description": "Nous recherchons un développeur Python maîtrisant Django et Kubernetes."},
    )

    assert response.status_code == 200
    body = response.json()
    assert "python" in body["matched_keywords"]
    assert "kubernetes" in body["missing_keywords"]


def test_ats_analysis_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.post("/api/cv/{0}/ats-analysis".format(cv_id), json={})
    assert response.status_code == 404
