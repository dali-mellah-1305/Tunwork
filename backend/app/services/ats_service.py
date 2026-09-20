"""Analyse ATS : heuristiques deterministes, sans dependance au service IA.

Volontairement independant du service IA (voir `services/ai/`) : l'analyse
ATS doit rester instantanee et disponible meme si le fournisseur IA est
indisponible ou non configure - c'est justement le genre de fonctionnalite
qui doit continuer a marcher dans ce cas.
"""

import re
from typing import Dict, List

from app.models_mongo.cv import Cv
from app.services.cv_text import FRENCH_STOPWORDS, WORD_RE, cv_full_text

NUMBER_RE = re.compile(r"\b\d+([.,]\d+)?\s*(%|k€|€|k\$|\$|ans?|mois|personnes?|clients?|projets?)?\b", re.IGNORECASE)

MAX_KEYWORDS = 15

# Cavi's bilingual action-verb heuristic, shared with the native audit.
ACTION_VERBS = re.compile(
    r'\b(développé|conçu|optimisé|piloté|dirigé|implémenté|créé|géré|coordonné|automatisé|'
    r'accéléré|augmenté|réduit|restructuré|négocié|supervisé|animé|déployé|analysé|formé|'
    r'orchestré|intégré|engineered|designed|built|led|managed|improved|increased|developed)\b', re.I
)


def has_action_verbs(cv: Cv) -> bool:
    return any(ACTION_VERBS.search(' '.join([exp.description or ''] + (exp.missions or []) +
                                          (exp.achievements or []))) for exp in cv.experiences)

SECTION_LABELS = {
    "contact": "Coordonnées de contact",
    "headline": "Titre professionnel",
    "summary": "Profil professionnel",
    "experiences": "Expériences professionnelles",
    "education": "Formations",
    "skills": "Compétences",
    "languages": "Langues",
}


def _extract_keywords(text: str) -> List[str]:
    words = [match.group(0).lower().strip(".") for match in WORD_RE.finditer(text)]
    counts: Dict[str, int] = {}
    for word in words:
        if not word or word in FRENCH_STOPWORDS:
            continue
        counts[word] = counts.get(word, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [word for word, _ in ranked[:MAX_KEYWORDS]]


def _missing_sections(cv: Cv) -> List[str]:
    missing = []
    if not (cv.first_name and cv.last_name and cv.email and cv.phone):
        missing.append(SECTION_LABELS["contact"])
    if not cv.headline:
        missing.append(SECTION_LABELS["headline"])
    if not cv.professional_summary:
        missing.append(SECTION_LABELS["summary"])
    if not cv.experiences:
        missing.append(SECTION_LABELS["experiences"])
    if not cv.education_entries:
        missing.append(SECTION_LABELS["education"])
    if len(cv.skills) < 3:
        missing.append(SECTION_LABELS["skills"])
    if not cv.languages:
        missing.append(SECTION_LABELS["languages"])
    return missing


def _length_feedback(word_count: int) -> str:
    if word_count < 120:
        return "Le CV semble très court : détaillez davantage vos expériences et compétences."
    if word_count > 1200:
        return "Le CV est très long : envisagez de le condenser pour rester lisible rapidement."
    return "La longueur du CV est raisonnable."


def _readability_feedback(cv: Cv) -> str:
    sentences = re.split(r"[.!?\n]+", cv.professional_summary or "")
    sentences = [s for s in sentences if s.strip()]
    if not sentences:
        return "Ajoutez un résumé professionnel pour améliorer la lisibilité globale."
    avg_len = sum(len(s.split()) for s in sentences) / len(sentences)
    if avg_len > 30:
        return "Les phrases du résumé sont longues : privilégiez des phrases courtes et directes."
    return "Le résumé est rédigé dans un style clair et lisible."


def _has_quantified_results(cv: Cv) -> bool:
    for exp in cv.experiences:
        text = " ".join([exp.description or ""] + (exp.missions or []) + (exp.achievements or []))
        if NUMBER_RE.search(text):
            return True
    for project in cv.projects:
        text = " ".join([project.description or ""] + (project.achievements or []))
        if NUMBER_RE.search(text):
            return True
    return False


def _chronology_consistent(cv: Cv) -> bool:
    dated = [exp for exp in cv.experiences if exp.start_date is not None]
    if len(dated) < 2:
        return True
    ordered = sorted(dated, key=lambda exp: exp.order_index)
    for previous, current in zip(ordered, ordered[1:]):
        previous_key = previous.end_date or (None if previous.is_current else previous.start_date)
        if previous.is_current:
            # Un poste "actuel" doit rester le plus recent (premier de la liste).
            continue
        if previous_key and current.start_date and previous_key < current.start_date:
            return False
    return True


def analyze(cv: Cv, job_description: str = "") -> Dict:
    """Calcule un rapport ATS deterministe. `job_description` est optionnelle."""
    full_text = cv_full_text(cv)
    full_text_lower = full_text.lower()

    missing_sections = _missing_sections(cv)
    word_count = len(full_text.split())
    has_quantified = _has_quantified_results(cv)
    chronology_ok = _chronology_consistent(cv)

    matched_keywords: List[str] = []
    missing_keywords: List[str] = []
    if job_description.strip():
        job_keywords = _extract_keywords(job_description)
        for keyword in job_keywords:
            if keyword in full_text_lower:
                matched_keywords.append(keyword)
            else:
                missing_keywords.append(keyword)

    score = 100
    score -= 12 * len(missing_sections)
    if not has_quantified and cv.experiences:
        score -= 10
    if not chronology_ok:
        score -= 8
    if job_description.strip() and job_keywords:
        match_ratio = len(matched_keywords) / len(job_keywords)
        score = round(score * (0.6 + 0.4 * match_ratio))
    score = max(0, min(100, score))

    recommendations: List[str] = []
    for section in missing_sections:
        recommendations.append("Complétez la section : {0}.".format(section))
    if not has_quantified and cv.experiences:
        recommendations.append("Ajoutez des résultats chiffrés à vos expériences (ex. % d'amélioration, volumes gérés).")
    if not chronology_ok:
        recommendations.append("Vérifiez l'ordre chronologique de vos expériences.")
    if missing_keywords:
        recommendations.append(
            "Mots-clés de l'offre absents du CV : {0}.".format(", ".join(missing_keywords[:8]))
        )
    if not recommendations:
        recommendations.append("Le CV couvre les points clés analysés — pensez à le relire une dernière fois.")

    return {
        "score": score,
        "matched_keywords": matched_keywords,
        "missing_keywords": missing_keywords,
        "missing_sections": missing_sections,
        "length_feedback": _length_feedback(word_count),
        "readability_feedback": _readability_feedback(cv),
        "has_quantified_results": has_quantified,
        "chronology_consistent": chronology_ok,
        "recommendations": recommendations,
    }
