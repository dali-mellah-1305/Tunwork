"""Tests d'integration de l'endpoint `GET /cv/{cv_id}/recommended-jobs`."""

import json

import pytest

from app.services import job_matching

SECOND_USER_PAYLOAD = {
    "full_name": "Nadia Lefevre",
    "email": "nadia@example.com",
    "password": "AutreMotDePasse1",
    "password_confirm": "AutreMotDePasse1",
    "accept_terms": True,
}

SAMPLE_JOBS = [
    {
        "job_title": "Développeur Python",
        "company": "Acme",
        "location": "Tunis",
        "contract_type": "CDI",
        "experience_level": "2-5 ans",
        "education_level": "Licence, Ingénieur",
        "category": "Développement",
        "description": "Backend Python, API REST, PostgreSQL.",
        "requirements": "Rigueur et autonomie.\nCompétences : Python, SQL, Docker",
        "job_url": "https://example.test/python",
        "publication_date": "2026-01-01",
    },
    {
        "job_title": "Comptable",
        "company": "Beta",
        "location": "Sfax",
        "contract_type": "CDD",
        "description": "Tenue de la comptabilité générale et déclarations fiscales.",
        "requirements": "Compétences : Comptabilité, Fiscalité",
        "job_url": "https://example.test/compta",
        "publication_date": "2026-02-01",
    },
]


@pytest.fixture(autouse=True)
def _job_db(tmp_path, monkeypatch):
    path = tmp_path / "tunijobs_jobs.json"
    path.write_text(json.dumps(SAMPLE_JOBS), encoding="utf-8")
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(path))
    job_matching._cache = None
    yield
    job_matching._cache = None


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def test_recommended_jobs_requires_authentication(client):
    response = client.get("/api/cv/1/recommended-jobs")
    assert response.status_code == 401


def test_recommended_jobs_owned_by_another_user_returns_404(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    client.cookies.clear()
    _register_and_login(client, SECOND_USER_PAYLOAD)

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")
    assert response.status_code == 404


def test_recommended_jobs_returns_all_jobs_sorted_by_score(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(
        f"/api/cv/{cv_id}/skills",
        json=[
            {"name": "Python", "category": "technique"},
            {"name": "SQL", "category": "technique"},
            {"name": "Docker", "category": "outils"},
        ],
    )
    client.patch(f"/api/cv/{cv_id}", json={"headline": "Développeuse Python", "years_experience": 3})

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")

    assert response.status_code == 200
    jobs = response.json()
    assert len(jobs) == 2
    scores = [job["score"] for job in jobs]
    assert scores == sorted(scores, reverse=True)
    assert jobs[0]["job_title"] == "Développeur Python"
    assert jobs[0]["score"] > jobs[1]["score"]


def test_recommended_jobs_matched_and_missing_skills_come_from_the_offer(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]
    client.put(f"/api/cv/{cv_id}/skills", json=[{"name": "Python", "category": "technique"}])

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")

    python_job = next(job for job in response.json() if job["job_title"] == "Développeur Python")
    assert python_job["matched_skills"] == ["Python"]
    assert sorted(python_job["missing_skills"]) == ["Docker", "SQL"]
    # Aucune competence hors de la liste de l'offre ne doit apparaitre.
    assert set(python_job["matched_skills"]) <= {"Python", "SQL", "Docker"}
    assert set(python_job["missing_skills"]) <= {"Python", "SQL", "Docker"}


def test_recommended_jobs_response_contains_no_duplicate_offers(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")

    urls = [job["job_url"] for job in response.json()]
    assert len(urls) == len(set(urls))


def test_recommended_jobs_on_a_cv_with_no_data_still_returns_scored_offers(client, valid_payload):
    """CV vide (sans competences ni experience) : ne doit pas planter, scores bas."""
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")

    assert response.status_code == 200
    jobs = response.json()
    assert len(jobs) == 2
    assert all(0 <= job["score"] <= 100 for job in jobs)


def test_recommended_jobs_returns_503_when_job_db_is_unavailable(client, valid_payload, monkeypatch, tmp_path):
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(tmp_path / "absent.json"))
    job_matching._cache = None
    _register_and_login(client, valid_payload)
    cv_id = client.post("/api/cv", json={}).json()["id"]

    response = client.get(f"/api/cv/{cv_id}/recommended-jobs")

    assert response.status_code == 503
