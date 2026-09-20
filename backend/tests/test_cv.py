"""Tests d'integration des routes CV (CRUD principal)."""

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


# --------------------------------------------------------------------------
# Creation / liste
# --------------------------------------------------------------------------


def test_create_cv_requires_authentication(client):
    response = client.post("/api/cv", json={})

    assert response.status_code == 401


def test_create_cv_returns_defaults(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.post("/api/cv", json={})

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Mon CV"
    assert body["status"] == "draft"
    assert body["language"] == "fr"
    assert body["completeness_score"] == 0
    assert body["experiences"] == []
    assert body["other_links"] == []
    assert body["design_settings"]["columns"] == 1
    assert body["sections_order"][0] == "summary"


def test_create_cv_with_custom_name(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.post("/api/cv", json={"name": "CV Développeur Full Stack"})

    assert response.status_code == 201
    assert response.json()["name"] == "CV Développeur Full Stack"


def test_list_cvs_returns_only_own_cvs(client, valid_payload):
    _register_and_login(client, valid_payload)
    client.post("/api/cv", json={"name": "CV A"})
    client.post("/api/cv", json={"name": "CV B"})

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)
    client.post("/api/cv", json={"name": "CV de Nadia"})

    response = client.get("/api/cv")

    assert response.status_code == 200
    names = [item["name"] for item in response.json()]
    assert names == ["CV de Nadia"]


def test_list_cvs_requires_authentication(client):
    response = client.get("/api/cv")

    assert response.status_code == 401


# --------------------------------------------------------------------------
# Lecture
# --------------------------------------------------------------------------


def test_read_cv_returns_full_representation(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.get("/api/cv/{0}".format(cv_id))

    assert response.status_code == 200
    assert response.json()["id"] == cv_id


def test_read_cv_not_found_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)

    response = client.get("/api/cv/999999")

    assert response.status_code == 404
    assert response.json()["message"] == "CV introuvable."


def test_read_cv_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.get("/api/cv/{0}".format(cv_id))

    assert response.status_code == 404


# --------------------------------------------------------------------------
# Mise a jour
# --------------------------------------------------------------------------


def test_update_cv_applies_partial_fields(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.patch(
        "/api/cv/{0}".format(cv_id),
        json={"first_name": "Camille", "headline": "Ingenieure logicielle"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["first_name"] == "Camille"
    assert body["headline"] == "Ingenieure logicielle"
    assert body["last_name"] == "Moreau"


def test_update_cv_recomputes_completeness(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.patch(
        "/api/cv/{0}".format(cv_id),
        json={
            "first_name": "Camille",
            "last_name": "Moreau",
            "email": "camille@example.com",
            "phone": "0600000000",
            "headline": "Ingenieure logicielle",
        },
    )

    assert response.status_code == 200
    assert response.json()["completeness_score"] == 25  # contact (15) + headline (10)


def test_update_cv_rejects_invalid_url(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.patch("/api/cv/{0}".format(cv_id), json={"linkedin_url": "pas-une-url"})

    assert response.status_code == 422


def test_update_cv_rejects_invalid_status(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.patch("/api/cv/{0}".format(cv_id), json={"status": "archive"})

    assert response.status_code == 422


def test_update_cv_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.patch("/api/cv/{0}".format(cv_id), json={"first_name": "Intrus"})

    assert response.status_code == 404


# --------------------------------------------------------------------------
# Suppression
# --------------------------------------------------------------------------


def test_delete_cv_removes_it(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.delete("/api/cv/{0}".format(cv_id))

    assert response.status_code == 204
    assert client.get("/api/cv/{0}".format(cv_id)).status_code == 404


def test_delete_cv_owned_by_another_user_returns_404_and_keeps_it(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)
    response = client.delete("/api/cv/{0}".format(cv_id))
    assert response.status_code == 404

    client.cookies.clear()
    _register_and_login(client, valid_payload)
    assert client.get("/api/cv/{0}".format(cv_id)).status_code == 200


# --------------------------------------------------------------------------
# Duplication
# --------------------------------------------------------------------------


def test_duplicate_cv_creates_independent_copy(client, valid_payload):
    _register_and_login(client, valid_payload)
    original_id = client.post("/api/cv", json={"name": "CV Développeur"}).json()["id"]
    client.patch("/api/cv/{0}".format(original_id), json={"first_name": "Camille"})

    response = client.post("/api/cv/{0}/duplicate".format(original_id))

    assert response.status_code == 201
    clone = response.json()
    assert clone["id"] != original_id
    assert clone["name"] == "CV Développeur (copie)"
    assert clone["first_name"] == "Camille"

    client.patch("/api/cv/{0}".format(clone["id"]), json={"first_name": "Autre"})
    original = client.get("/api/cv/{0}".format(original_id)).json()
    assert original["first_name"] == "Camille"
