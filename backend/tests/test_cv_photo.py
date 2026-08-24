"""Tests d'integration de l'upload de la photo de profil d'un CV."""

from app.core.config import settings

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


def test_upload_photo_success_sets_photo_url(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post(
        "/api/cv/{0}/photo".format(cv_id),
        files={"file": ("photo.jpg", b"fake-image-bytes", "image/jpeg")},
    )

    assert response.status_code == 200
    photo_url = response.json()["photo_url"]
    assert photo_url.startswith("/api/uploads/cv_photos/")

    cv = client.get("/api/cv/{0}".format(cv_id)).json()
    assert cv["photo_url"] == photo_url


def test_upload_photo_rejects_invalid_type(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.post(
        "/api/cv/{0}/photo".format(cv_id),
        files={"file": ("cv.pdf", b"%PDF-1.4", "application/pdf")},
    )

    assert response.status_code == 422


def test_upload_photo_rejects_oversized_file(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    oversized = b"x" * ((settings.MAX_PHOTO_SIZE_MB + 1) * 1024 * 1024)
    response = client.post(
        "/api/cv/{0}/photo".format(cv_id),
        files={"file": ("photo.jpg", oversized, "image/jpeg")},
    )

    assert response.status_code == 413


def test_upload_photo_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.post(
        "/api/cv/{0}/photo".format(cv_id),
        files={"file": ("photo.jpg", b"fake-image-bytes", "image/jpeg")},
    )

    assert response.status_code == 404


def test_delete_photo_clears_photo_url(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.post(
        "/api/cv/{0}/photo".format(cv_id),
        files={"file": ("photo.jpg", b"fake-image-bytes", "image/jpeg")},
    )

    response = client.delete("/api/cv/{0}/photo".format(cv_id))

    assert response.status_code == 200
    assert response.json()["photo_url"] is None
