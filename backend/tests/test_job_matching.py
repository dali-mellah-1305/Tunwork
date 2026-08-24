"""Tests unitaires du moteur de recommandation d'offres (`job_matching.py`).

Utilise des objets `SimpleNamespace` plutot que des instances SQLAlchemy
reelles : `job_matching` n'accede qu'a des attributs simples (duck typing),
et ces tests portent sur la logique de matching, pas sur la persistance.
"""

import json
from types import SimpleNamespace

import pytest

from app.services import job_matching


@pytest.fixture(autouse=True)
def _reset_cache():
    job_matching._cache = None
    yield
    job_matching._cache = None


def _experience(job_title, company="Acme", description="", technologies=None, order_index=0):
    return SimpleNamespace(
        job_title=job_title,
        company=company,
        description=description,
        technologies=technologies or [],
        missions=[],
        achievements=[],
        order_index=order_index,
    )


def _education(degree, institution="Universite"):
    return SimpleNamespace(degree=degree, institution=institution)


def _skill(name):
    return SimpleNamespace(name=name)


def _make_cv(**overrides):
    base = dict(
        headline=None,
        professional_summary=None,
        target_job_title=None,
        target_job_description=None,
        target_sector=None,
        years_experience=None,
        city=None,
        region=None,
        country=None,
        skills=[],
        experiences=[],
        education_entries=[],
        projects=[],
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def _make_job(**overrides):
    base = dict(
        job_title="Développeur Python",
        company="Acme",
        location="Tunis",
        contract_type="CDI",
        experience_level="2-5 ans",
        education_level="Licence, Ingénieur",
        category="Développement",
        description="Nous recherchons un développeur Python pour notre équipe backend.",
        requirements="Maîtrise de Python et SQL requise.\nCompétences : Python, SQL, Docker",
        job_url="https://example.test/job",
        publication_date="2026-01-01",
        required_skills=["Python", "SQL", "Docker"],
        experience_range=(2.0, 5.0),
        education_range=(3, 5),
        tokens=["developpeur", "python", "developpement", "recherchons", "backend", "maitrise", "sql", "requise"],
    )
    base.update(overrides)
    return job_matching.JobRecord(**base)


def _index_job(job):
    """Reproduit ce que `get_indexed_jobs` fait normalement : construire l'IDF
    du corpus puis le vecteur TF-IDF de chaque offre. Necessaire ici car ces
    tests construisent des `JobRecord` directement, sans passer par le
    chargement/cache du fichier."""
    idf = job_matching._build_idf([job.tokens])
    job.tfidf_vector = job_matching._tfidf_vector(job.tokens, idf)
    return idf


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1-2 ans", (1.0, 2.0)),
        ("6-12 mois", (0.5, 1.0)),
        ("Sans expérience", (0.0, 0.0)),
        (None, None),
        ("", None),
        ("profil polyvalent", None),
    ],
)
def test_parse_experience_range(text, expected):
    assert job_matching._parse_experience_range(text) == expected


def test_extract_job_skills_reads_the_trailing_marker():
    requirements = "Vous êtes rigoureux.\nAutonomie requise.\nCompétences : Python, SQL, Docker"
    assert job_matching._extract_job_skills(requirements) == ["Python", "SQL", "Docker"]


def test_extract_job_skills_returns_empty_list_without_marker():
    assert job_matching._extract_job_skills("Aucune compétence listée ici.") == []


def test_extract_job_skills_handles_empty_input():
    assert job_matching._extract_job_skills("") == []


def test_extract_job_skills_filters_self_referential_noise_term():
    """Vu en donnees reelles : une offre etiquetee 'Compétences : compétences,
    organisation, terrain' - le mot 'competences' n'est pas une vraie
    competence, il doit etre filtre sans toucher au reste de la liste."""
    requirements = "Profil polyvalent.\nCompétences : compétences, organisation, terrain"
    assert job_matching._extract_job_skills(requirements) == ["organisation", "terrain"]


# ---------------------------------------------------------------------------
# Competences : normalisation / synonymes
# ---------------------------------------------------------------------------


def test_score_skills_matches_normalized_synonym_variants():
    cv = _make_cv(skills=[_skill("ReactJS"), _skill("Node.js")])
    score, matched, missing = job_matching._score_skills(cv, ["React", "Node", "Docker"])
    assert score == pytest.approx(2 / 3)
    assert sorted(matched) == ["Node", "React"]
    assert missing == ["Docker"]


def test_score_skills_never_invents_a_skill_not_in_the_job():
    cv = _make_cv(skills=[_skill("Kubernetes"), _skill("Terraform")])
    score, matched, missing = job_matching._score_skills(cv, ["Python"])
    assert matched == []
    assert missing == ["Python"]
    # Rien issu du CV (Kubernetes/Terraform) ne doit apparaitre : ce ne sont
    # pas des competences demandees par l'offre.
    assert "Kubernetes" not in matched and "Kubernetes" not in missing


def test_score_skills_is_none_when_job_lists_no_skill():
    cv = _make_cv(skills=[_skill("Python")])
    score, matched, missing = job_matching._score_skills(cv, [])
    assert score is None
    assert matched == []
    assert missing == []


# ---------------------------------------------------------------------------
# calculate_job_match : bornes, redistribution, coherence relative
# ---------------------------------------------------------------------------


def test_calculate_job_match_score_is_bounded_and_breakdown_complete():
    cv = _make_cv(skills=[_skill("Python")], years_experience=3)
    job = _make_job()
    idf = _index_job(job)

    result = job_matching.calculate_job_match(cv, job, idf)

    assert 0 <= result["score"] <= 100
    assert set(result["breakdown"].keys()) == {"skills", "semantic", "experience", "education", "location", "title"}
    assert all(0 <= value <= 100 for value in result["breakdown"].values())
    assert result["reasons"]


def test_calculate_job_match_redistributes_weight_when_job_data_is_missing():
    """Offre sans niveau d'experience/formation/localisation : ne doit pas planter,
    et le score ne doit pas etre ecrase par des criteres non calculables."""
    cv = _make_cv(skills=[_skill("Python"), _skill("SQL"), _skill("Docker")], years_experience=3)
    job = _make_job(experience_level=None, experience_range=None, education_level=None, education_range=None, location=None)
    idf = _index_job(job)

    result = job_matching.calculate_job_match(cv, job, idf)

    # Toutes les competences demandees sont couvertes : avec skills+semantic+title
    # comme seuls criteres disponibles, le score doit rester eleve, pas nul.
    assert result["score"] > 50
    assert result["breakdown"]["experience"] == 0
    assert result["breakdown"]["education"] == 0
    assert result["breakdown"]["location"] == 0


def test_calculate_job_match_scores_higher_for_a_closely_matching_cv():
    job = _make_job()
    idf = _index_job(job)

    strong_cv = _make_cv(
        headline="Développeuse Python",
        target_job_title="Développeur Python",
        skills=[_skill("Python"), _skill("SQL"), _skill("Docker")],
        experiences=[_experience("Développeuse Python", technologies=["Python", "SQL"])],
        years_experience=3,
    )
    weak_cv = _make_cv(
        headline="Chargée de recrutement",
        skills=[_skill("Sourcing"), _skill("Entretiens")],
        experiences=[_experience("Chargée de recrutement RH")],
        years_experience=8,
    )

    strong_result = job_matching.calculate_job_match(strong_cv, job, idf)
    weak_result = job_matching.calculate_job_match(weak_cv, job, idf)

    assert strong_result["score"] > weak_result["score"]


def test_calculate_job_match_handles_completely_empty_cv_without_error():
    cv = _make_cv()
    job = _make_job()
    idf = _index_job(job)

    result = job_matching.calculate_job_match(cv, job, idf)

    assert result["score"] == 0
    assert result["matched_skills"] == []
    assert result["missing_skills"] == job.required_skills


# ---------------------------------------------------------------------------
# Chargement du corpus : cache, deduplication, tri
# ---------------------------------------------------------------------------


def _write_job_db(tmp_path, jobs):
    path = tmp_path / "tunijobs_jobs.json"
    path.write_text(json.dumps(jobs), encoding="utf-8")
    return path


def test_get_indexed_jobs_deduplicates_by_job_url(tmp_path, monkeypatch):
    jobs = [
        {
            "job_title": "Développeur Python",
            "company": "Acme",
            "requirements": "Compétences : Python",
            "job_url": "https://example.test/1",
        },
        {
            "job_title": "Développeur Python (doublon)",
            "company": "Acme",
            "requirements": "Compétences : Python",
            "job_url": "https://example.test/1",
        },
        {
            "job_title": "Data Analyst",
            "company": "Beta",
            "requirements": "Compétences : SQL, Power BI",
            "job_url": "https://example.test/2",
        },
    ]
    path = _write_job_db(tmp_path, jobs)
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(path))

    records, _idf = job_matching.get_indexed_jobs()

    assert len(records) == 2
    assert {record.job_url for record in records} == {"https://example.test/1", "https://example.test/2"}


def test_get_recommended_jobs_sorted_by_score_descending(tmp_path, monkeypatch):
    jobs = [
        {
            "job_title": "Développeur Python",
            "company": "Acme",
            "description": "Backend Python, API REST.",
            "requirements": "Compétences : Python, SQL, Docker",
            "job_url": "https://example.test/python",
            "experience_level": "2-5 ans",
        },
        {
            "job_title": "Comptable",
            "company": "Beta",
            "description": "Tenue de la comptabilité générale.",
            "requirements": "Compétences : Comptabilité, Fiscalité",
            "job_url": "https://example.test/compta",
        },
    ]
    path = _write_job_db(tmp_path, jobs)
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(path))

    cv = _make_cv(
        headline="Développeuse Python",
        skills=[_skill("Python"), _skill("SQL"), _skill("Docker")],
        years_experience=3,
    )

    results = job_matching.get_recommended_jobs(cv)

    assert [job["score"] for job in results] == sorted((job["score"] for job in results), reverse=True)
    assert results[0]["job_title"] == "Développeur Python"


def test_get_indexed_jobs_raises_typed_error_when_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(tmp_path / "absent.json"))

    with pytest.raises(job_matching.JobDataUnavailableError):
        job_matching.get_indexed_jobs()


def test_get_indexed_jobs_raises_typed_error_on_malformed_json(tmp_path, monkeypatch):
    path = tmp_path / "broken.json"
    path.write_text("{not valid json", encoding="utf-8")
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(path))

    with pytest.raises(job_matching.JobDataUnavailableError):
        job_matching.get_indexed_jobs()


def test_get_indexed_jobs_caches_until_file_changes(tmp_path, monkeypatch):
    jobs = [{"job_title": "A", "company": "Acme", "requirements": "Compétences : Python", "job_url": "u1"}]
    path = _write_job_db(tmp_path, jobs)
    monkeypatch.setattr(job_matching.settings, "JOB_DB_PATH", str(path))

    first_records, _ = job_matching.get_indexed_jobs()
    second_records, _ = job_matching.get_indexed_jobs()
    assert first_records is second_records  # meme objet cache, pas recalcule

    jobs.append({"job_title": "B", "company": "Beta", "requirements": "Compétences : SQL", "job_url": "u2"})
    path.write_text(json.dumps(jobs), encoding="utf-8")
    import os
    import time

    time.sleep(0.01)
    os.utime(path, None)  # force un mtime different meme sur un FS a faible resolution

    third_records, _ = job_matching.get_indexed_jobs()
    assert len(third_records) == 2
