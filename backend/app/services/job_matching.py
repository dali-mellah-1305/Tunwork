"""Recommandation d'offres d'emploi : matching CV <-> job_db/tunijobs_jobs.json.

Approche hybride deterministe, sans dependance lourde (pas d'embeddings/
sentence-transformers : le corpus local ne compte que quelques dizaines
d'offres, une similarite TF-IDF + cosinus pure Python suffit et reste
instantanee). Le detail de chaque critere est volontairement explicite et
testable independamment (`calculate_job_match`), pour pouvoir remplacer plus
tard un seul critere (ex. `_score_semantic` par des embeddings) sans toucher
au reste du pipeline ni a l'API.

Cache : `job_db/tunijobs_jobs.json` et l'index TF-IDF associe sont recalcules
uniquement quand la date de modification du fichier change, jamais a chaque
requete.
"""

from __future__ import annotations

import json
import math
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from app.core.config import settings
from app.models_mongo.cv import Cv
from app.services.cv_text import cv_full_text, strip_accents, tokenize

WEIGHTS: Dict[str, float] = {
    "skills": 0.35,
    "semantic": 0.30,
    "experience": 0.15,
    "education": 0.10,
    "location": 0.05,
    "title": 0.05,
}

_EXCERPT_LENGTH = 220


class JobDataUnavailableError(Exception):
    """`job_db/tunijobs_jobs.json` est introuvable, illisible ou mal forme."""


@dataclass
class JobRecord:
    job_title: str
    company: str
    location: Optional[str]
    contract_type: Optional[str]
    experience_level: Optional[str]
    education_level: Optional[str]
    category: Optional[str]
    description: str
    requirements: str
    job_url: str
    publication_date: Optional[str]
    required_skills: List[str]
    experience_range: Optional[Tuple[float, float]]
    education_range: Optional[Tuple[int, int]]
    tokens: List[str]
    tfidf_vector: Dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Chargement + cache du corpus d'offres
# ---------------------------------------------------------------------------

_cache_lock = threading.Lock()
_cache: Optional[Tuple[float, List[JobRecord], Dict[str, float]]] = None


def _resolve_job_db_path() -> Path:
    if settings.JOB_DB_PATH.strip():
        return Path(settings.JOB_DB_PATH)
    # Racine du depot : backend/app/services/job_matching.py -> ../../../..
    return Path(__file__).resolve().parents[3] / "job_db" / "tunijobs_jobs.json"


def _job_db_mtime() -> float:
    try:
        return _resolve_job_db_path().stat().st_mtime
    except OSError:
        return -1.0


def _load_raw_jobs() -> List[dict]:
    path = _resolve_job_db_path()
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise JobDataUnavailableError(f"Lecture impossible de {path}") from exc
    if not isinstance(data, list):
        raise JobDataUnavailableError("job_db/tunijobs_jobs.json doit contenir une liste d'offres.")
    return data


def _build_job_records(raw_jobs: Sequence[dict]) -> List[JobRecord]:
    seen_urls: set = set()
    records: List[JobRecord] = []
    for raw in raw_jobs:
        if not isinstance(raw, dict):
            continue
        url = (raw.get("job_url") or "").strip()
        if url:
            if url in seen_urls:
                continue
            seen_urls.add(url)
        title = (raw.get("job_title") or "").strip()
        company = (raw.get("company") or "").strip()
        if not title or not company:
            continue
        description = raw.get("description") or ""
        requirements = raw.get("requirements") or ""
        category = raw.get("category") or None
        records.append(
            JobRecord(
                job_title=title,
                company=company,
                location=(raw.get("location") or None),
                contract_type=(raw.get("contract_type") or None),
                experience_level=(raw.get("experience_level") or None),
                education_level=(raw.get("education_level") or None),
                category=category,
                description=description,
                requirements=requirements,
                job_url=url,
                publication_date=(raw.get("publication_date") or None),
                required_skills=_extract_job_skills(requirements),
                experience_range=_parse_experience_range(raw.get("experience_level")),
                education_range=_parse_education_range(raw.get("education_level")),
                tokens=tokenize(f"{title} {category or ''} {description} {requirements}"),
            )
        )
    return records


def get_indexed_jobs() -> Tuple[List[JobRecord], Dict[str, float]]:
    """Retourne les offres normalisees et l'IDF du corpus, recalcules seulement si le fichier a change."""
    global _cache
    current_mtime = _job_db_mtime()
    if current_mtime < 0:
        raise JobDataUnavailableError(str(_resolve_job_db_path()))

    with _cache_lock:
        if _cache is not None and _cache[0] == current_mtime:
            return _cache[1], _cache[2]

        raw_jobs = _load_raw_jobs()
        jobs = _build_job_records(raw_jobs)
        idf = _build_idf([job.tokens for job in jobs])
        for job in jobs:
            job.tfidf_vector = _tfidf_vector(job.tokens, idf)

        _cache = (current_mtime, jobs, idf)
        return jobs, idf


def find_job_record(job_url: str) -> Optional[JobRecord]:
    """Offre du corpus dont l'URL est exactement `job_url` (celle renvoyee par les recommandations), ou None."""
    try:
        jobs, _idf = get_indexed_jobs()
    except JobDataUnavailableError:
        return None
    wanted = job_url.strip()
    return next((job for job in jobs if job.job_url == wanted), None)


# ---------------------------------------------------------------------------
# Similarite semantique : TF-IDF + cosinus, pure Python (corpus trop petit
# pour justifier numpy/scikit-learn, et surtout des embeddings/torch : voir
# le choix deja fait pour l'OCR d'isoler les dependances lourdes plutot que
# de les ajouter au backend).
# ---------------------------------------------------------------------------


def _term_frequencies(tokens: Sequence[str]) -> Dict[str, float]:
    counts: Dict[str, int] = {}
    for token in tokens:
        counts[token] = counts.get(token, 0) + 1
    return {term: 1.0 + math.log(count) for term, count in counts.items()}


def _build_idf(token_lists: Sequence[Sequence[str]]) -> Dict[str, float]:
    document_count = len(token_lists)
    doc_frequency: Dict[str, int] = {}
    for tokens in token_lists:
        for term in set(tokens):
            doc_frequency[term] = doc_frequency.get(term, 0) + 1
    return {
        term: math.log((document_count + 1) / (count + 1)) + 1.0 for term, count in doc_frequency.items()
    }


def _tfidf_vector(tokens: Sequence[str], idf: Dict[str, float]) -> Dict[str, float]:
    tf = _term_frequencies(tokens)
    return {term: weight * idf.get(term, 0.0) for term, weight in tf.items()}


def _cosine_similarity(vector_a: Dict[str, float], vector_b: Dict[str, float]) -> float:
    if not vector_a or not vector_b:
        return 0.0
    common_terms = set(vector_a) & set(vector_b)
    dot_product = sum(vector_a[term] * vector_b[term] for term in common_terms)
    norm_a = math.sqrt(sum(value * value for value in vector_a.values()))
    norm_b = math.sqrt(sum(value * value for value in vector_b.values()))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot_product / (norm_a * norm_b)


def _score_semantic(cv: Cv, job: JobRecord, idf: Dict[str, float]) -> Optional[float]:
    if not job.tokens:
        return None
    candidate_text = " ".join(
        [
            cv_full_text(cv),
            cv.headline or "",
            cv.target_job_title or "",
            cv.target_job_description or "",
            cv.target_sector or "",
        ]
    )
    candidate_tokens = tokenize(candidate_text)
    if not candidate_tokens:
        return None
    candidate_vector = _tfidf_vector(candidate_tokens, idf)
    return _cosine_similarity(candidate_vector, job.tfidf_vector)


# ---------------------------------------------------------------------------
# Competences : extraction (offre) + normalisation + correspondance
# ---------------------------------------------------------------------------

_JOB_SKILLS_MARKER_RE = re.compile(r"comp[ée]tences\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)

# Variantes/synonymes courants observes sur des CV/offres tech et non-tech.
# Volontairement une liste modeste : le but est de couvrir les cas frequents,
# pas de remplacer un thesaurus complet.
_SKILL_SYNONYMS: Dict[str, str] = {
    "js": "javascript",
    "reactjs": "react",
    "react.js": "react",
    "vuejs": "vue",
    "vue.js": "vue",
    "nodejs": "node",
    "node.js": "node",
    "postgres": "postgresql",
    "power bi": "powerbi",
    "ml": "machine learning",
    "ia": "intelligence artificielle",
    "ai": "intelligence artificielle",
    "bdd": "base de donnees",
    "bases de donnees": "base de donnees",
    "amazon web services": "aws",
    "crm": "crm",
    "excel avance": "excel",
    "francais parle ecrit": "francais",
    "francais lu parle": "francais",
    "anglais courant": "anglais",
}


def _normalize_skill(name: str) -> str:
    normalized = strip_accents(name).lower()
    normalized = re.sub(r"[^a-z0-9+#.\s]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    if normalized in _SKILL_SYNONYMS:
        return _SKILL_SYNONYMS[normalized]
    if normalized.endswith("s") and len(normalized) > 4 and not normalized.endswith("ss"):
        singular = normalized[:-1]
        if singular in _SKILL_SYNONYMS:
            return _SKILL_SYNONYMS[singular]
        return singular
    return normalized


# Le scraping source etiquette parfois une offre avec le mot "competences"
# lui-meme comme si c'etait une competence (ex. "Compétences : compétences,
# organisation, ..."). Ce n'est pas une donnee inventee par ce module : le
# terme est filtre en memoire car il ne designe jamais une vraie competence.
_NOISE_SKILL_TERMS = {"competences", "competence", "skill", "skills"}


def _extract_job_skills(requirements: str) -> List[str]:
    if not requirements:
        return []
    matches = list(_JOB_SKILLS_MARKER_RE.finditer(requirements))
    if not matches:
        return []
    raw = matches[-1].group(1)
    parts = [part.strip() for part in raw.split(",")]
    return [part for part in parts if part and strip_accents(part).lower() not in _NOISE_SKILL_TERMS]


def _candidate_skill_names(cv: Cv) -> List[str]:
    names = [skill.name for skill in cv.skills if skill.name]
    for experience in cv.experiences:
        names.extend(experience.technologies or [])
    for project in cv.projects:
        names.extend(project.technologies or [])
    return names


def _score_skills(cv: Cv, job_skills: List[str]) -> Tuple[Optional[float], List[str], List[str]]:
    if not job_skills:
        return None, [], []
    candidate_normalized = {_normalize_skill(name) for name in _candidate_skill_names(cv) if name.strip()}
    matched: List[str] = []
    missing: List[str] = []
    for raw_skill in job_skills:
        if _normalize_skill(raw_skill) in candidate_normalized:
            matched.append(raw_skill)
        else:
            missing.append(raw_skill)
    return len(matched) / len(job_skills), matched, missing


# ---------------------------------------------------------------------------
# Experience
# ---------------------------------------------------------------------------

_EXP_RANGE_RE = re.compile(r"(\d+)\s*-\s*(\d+)\s*(an|ans|mois)", re.IGNORECASE)
_EXP_SINGLE_RE = re.compile(r"(\d+)\s*\+?\s*(an|ans|mois)", re.IGNORECASE)


def _parse_experience_range(text: Optional[str]) -> Optional[Tuple[float, float]]:
    if not text:
        return None
    normalized = strip_accents(text).lower()
    if "sans exp" in normalized:
        return (0.0, 0.0)
    match = _EXP_RANGE_RE.search(normalized)
    if match:
        low, high, unit = float(match.group(1)), float(match.group(2)), match.group(3)
        if unit.startswith("mois"):
            low, high = low / 12.0, high / 12.0
        return (low, high)
    match = _EXP_SINGLE_RE.search(normalized)
    if match:
        value, unit = float(match.group(1)), match.group(2)
        if unit.startswith("mois"):
            value = value / 12.0
        return (value, value)
    return None


def _score_experience(candidate_years: Optional[float], job_range: Optional[Tuple[float, float]]) -> Optional[float]:
    if candidate_years is None or job_range is None:
        return None
    low, high = job_range
    if low <= candidate_years <= high:
        return 1.0
    if candidate_years < low:
        gap = low - candidate_years
        return max(0.0, 1.0 - gap / max(low, 1.0))
    # Surqualifie : penalite plus douce qu'un manque d'experience.
    gap = candidate_years - high
    return max(0.3, 1.0 - 0.15 * gap)


# ---------------------------------------------------------------------------
# Formation
# ---------------------------------------------------------------------------

_EDUCATION_RANK: Dict[str, int] = {
    "doctorat": 6,
    "phd": 6,
    "mastere de recherche": 5,
    "mastere professionnel": 5,
    "mastere": 5,
    "master": 5,
    "ingenieur": 5,
    "bac + 5": 5,
    "bac+5": 5,
    "licence appliquee": 3,
    "licence": 3,
    "bac + 3": 3,
    "bac+3": 3,
    "technicien superieur": 2,
    "bts": 2,
    "btp": 2,
    "bac + 2": 2,
    "bac+2": 2,
    "bac": 1,
}


def _best_education_rank(text: str) -> Optional[int]:
    normalized = strip_accents(text).lower()
    best: Optional[int] = None
    for label, rank in _EDUCATION_RANK.items():
        if label in normalized and (best is None or rank > best):
            best = rank
    return best


def _parse_education_range(text: Optional[str]) -> Optional[Tuple[int, int]]:
    if not text:
        return None
    ranks = [rank for rank in (_best_education_rank(part) for part in text.split(",")) if rank is not None]
    if not ranks:
        return None
    return (min(ranks), max(ranks))


def _candidate_education_rank(cv: Cv) -> Optional[int]:
    ranks = [
        rank
        for rank in (_best_education_rank(edu.degree) for edu in cv.education_entries if edu.degree)
        if rank is not None
    ]
    return max(ranks) if ranks else None


def _score_education(candidate_rank: Optional[int], job_range: Optional[Tuple[int, int]]) -> Optional[float]:
    if candidate_rank is None or job_range is None:
        return None
    low, high = job_range
    if low <= candidate_rank <= high:
        return 1.0
    if candidate_rank < low:
        gap = low - candidate_rank
        return max(0.0, 1.0 - 0.25 * gap)
    return 0.8  # Surqualifie : ne penalise pas fortement.


# ---------------------------------------------------------------------------
# Localisation
# ---------------------------------------------------------------------------


def _score_location(cv: Cv, job_location: Optional[str]) -> Optional[float]:
    if not job_location:
        return None
    candidate_parts = [part for part in [cv.city, cv.region, cv.country] if part]
    if not candidate_parts:
        return None
    normalized_job_location = strip_accents(job_location).lower()
    for part in candidate_parts:
        if strip_accents(part).lower() in normalized_job_location:
            return 1.0
    return 0.25


# ---------------------------------------------------------------------------
# Intitule / domaine professionnel
# ---------------------------------------------------------------------------


def _candidate_title_tokens(cv: Cv) -> set:
    texts: List[str] = []
    if cv.target_job_title:
        texts.append(cv.target_job_title)
    if cv.headline:
        texts.append(cv.headline)
    recent_experiences = sorted(cv.experiences, key=lambda exp: exp.order_index)[:2]
    for experience in recent_experiences:
        texts.append(experience.job_title)
    tokens: set = set()
    for text in texts:
        tokens |= set(tokenize(text))
    return tokens


def _score_title(candidate_tokens: set, job: JobRecord) -> Optional[float]:
    if not candidate_tokens:
        return None
    job_tokens = set(tokenize(job.job_title)) | set(tokenize(job.category or ""))
    if not job_tokens:
        return None
    overlap = candidate_tokens & job_tokens
    if not overlap:
        return 0.0
    # Chevauchement (Szymkiewicz-Simpson) plutot que Jaccard : plus adapte a
    # des ensembles courts (intitules de poste) ou l'un peut etre un
    # sous-ensemble quasi complet de l'autre.
    return len(overlap) / min(len(candidate_tokens), len(job_tokens))


# ---------------------------------------------------------------------------
# Score final + explication
# ---------------------------------------------------------------------------


def _build_reasons(
    matched_skills: List[str],
    semantic_score: Optional[float],
    experience_score: Optional[float],
    title_score: Optional[float],
) -> List[str]:
    reasons: List[str] = []
    if matched_skills:
        sample = ", ".join(matched_skills[:3])
        suffix = "…" if len(matched_skills) > 3 else ""
        plural = "s" if len(matched_skills) > 1 else ""
        reasons.append(f"{len(matched_skills)} compétence{plural} recherchée{plural} en commun : {sample}{suffix}")
    if semantic_score is not None and semantic_score >= 0.35:
        reasons.append("Fort recoupement thématique entre votre profil et la description du poste.")
    if experience_score is not None and experience_score >= 0.8:
        reasons.append("Votre niveau d'expérience correspond à ce que recherche l'offre.")
    if title_score is not None and title_score >= 0.4:
        reasons.append("L'intitulé du poste est proche de votre profil ou de vos expériences récentes.")
    if not reasons:
        reasons.append("Compatibilité calculée à partir de l'ensemble de votre profil.")
    return reasons[:4]


def _excerpt(text: str, length: int = _EXCERPT_LENGTH) -> str:
    cleaned = " ".join(text.split())
    if len(cleaned) <= length:
        return cleaned
    truncated = cleaned[:length].rsplit(" ", 1)[0]
    return f"{truncated}…"


def calculate_job_match(cv: Cv, job: JobRecord, idf: Dict[str, float]) -> dict:
    """Score de compatibilite (0-100) entre un CV et une offre, avec detail par critere.

    Si un critere n'est pas calculable (donnee absente cote offre ou cote CV),
    son poids est redistribue entre les criteres disponibles plutot que
    compte comme un echec (0).
    """
    skill_score, matched_skills, missing_skills = _score_skills(cv, job.required_skills)
    semantic_score = _score_semantic(cv, job, idf)
    experience_score = _score_experience(cv.years_experience, job.experience_range)
    education_score = _score_education(_candidate_education_rank(cv), job.education_range)
    location_score = _score_location(cv, job.location)
    title_tokens = _candidate_title_tokens(cv)
    title_score = _score_title(title_tokens, job)

    scores: Dict[str, Optional[float]] = {
        "skills": skill_score,
        "semantic": semantic_score,
        "experience": experience_score,
        "education": education_score,
        "location": location_score,
        "title": title_score,
    }
    available = {key: value for key, value in scores.items() if value is not None}
    if available:
        total_weight = sum(WEIGHTS[key] for key in available)
        final_ratio = sum(available[key] * WEIGHTS[key] for key in available) / total_weight
    else:
        final_ratio = 0.0
    final_ratio = max(0.0, min(1.0, final_ratio))

    breakdown = {key: round((value or 0.0) * 100) for key, value in scores.items()}
    reasons = _build_reasons(matched_skills, semantic_score, experience_score, title_score)

    return {
        "score": round(final_ratio * 100),
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "reasons": reasons,
        "breakdown": breakdown,
    }


def get_recommended_jobs(cv: Cv) -> List[dict]:
    """Toutes les offres du corpus, scorees pour ce CV et triees par score decroissant."""
    jobs, idf = get_indexed_jobs()
    results: List[dict] = []
    for job in jobs:
        match = calculate_job_match(cv, job, idf)
        results.append(
            {
                "job_title": job.job_title,
                "company": job.company,
                "location": job.location,
                "contract_type": job.contract_type,
                "experience_level": job.experience_level,
                "education_level": job.education_level,
                "category": job.category,
                "description_excerpt": _excerpt(job.description),
                "required_skills": job.required_skills,
                "job_url": job.job_url,
                "publication_date": job.publication_date,
                **match,
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results
