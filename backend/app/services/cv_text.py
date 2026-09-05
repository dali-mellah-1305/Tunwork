"""Texte et tokens partages entre les services d'analyse de CV.

Extrait de `ats_service` pour etre reutilise par `job_matching` sans dupliquer
la logique de construction du texte complet d'un CV ni la tokenisation.
"""

import re
import unicodedata
from typing import List, Set

from app.models_mongo.cv import Cv

FRENCH_STOPWORDS: Set[str] = {
    "le", "la", "les", "un", "une", "des", "de", "du", "et", "ou", "a", "au", "aux",
    "en", "pour", "par", "sur", "avec", "sans", "dans", "ce", "cet", "cette", "ces",
    "son", "sa", "ses", "leur", "leurs", "nos", "notre", "vos", "votre", "il", "elle",
    "ils", "elles", "nous", "vous", "je", "tu", "on", "qui", "que", "quoi", "dont",
    "est", "sont", "etre", "avoir", "fait", "faire", "plus", "tres", "aussi", "comme",
    "mais", "donc", "car", "si", "ne", "pas", "vos", "votre", "afin", "ainsi", "chez",
    "the", "and", "or", "of", "to", "in", "for", "with", "a", "an",
}

WORD_RE = re.compile(r"[a-zà-ÿ][a-zà-ÿ0-9+#.]{2,}", re.IGNORECASE)


def strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(char for char in normalized if not unicodedata.combining(char))


def tokenize(text: str) -> List[str]:
    """Mots significatifs (minuscules, sans accents, sans mots vides)."""
    words = [strip_accents(match.group(0)).lower().strip(".") for match in WORD_RE.finditer(text)]
    return [word for word in words if word and word not in FRENCH_STOPWORDS]


def cv_full_text(cv: Cv) -> str:
    """Concatenation du contenu textuel exploitable d'un CV."""
    parts: List[str] = []
    if cv.headline:
        parts.append(cv.headline)
    if cv.professional_summary:
        parts.append(cv.professional_summary)
    for exp in cv.experiences:
        parts.append(exp.job_title)
        parts.append(exp.company)
        if exp.description:
            parts.append(exp.description)
        parts.extend(exp.missions or [])
        parts.extend(exp.achievements or [])
        parts.extend(exp.technologies or [])
    for edu in cv.education_entries:
        parts.append(edu.degree)
        parts.append(edu.institution)
    for skill in cv.skills:
        parts.append(skill.name)
    for project in cv.projects:
        parts.append(project.name)
        if project.description:
            parts.append(project.description)
        parts.extend(project.technologies or [])
    return "\n".join(parts)
