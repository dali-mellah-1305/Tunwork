"""Collecte et normalisation du contexte d'une lettre : CV + offre + parametres -> `CoverLetterContext`.

Premiere des trois couches (collecte -> prompt -> appel/reponse). Aucune
dependance au fournisseur IA. Chaque champ est tronque selon un budget explicite
pour maitriser le cout en tokens, et seules des donnees SAISIES par le candidat ou
publiees dans l'offre sont transmises. Minimisation : ni email, ni telephone,
ni adresse du candidat ne sont envoyes au modele (ils sont ajoutes par le code a l'export).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Dict, List, Optional

from app.models_mongo.cv import Cv
from app.models_mongo.job_offer import JobOffer
from app.schemas.cover_letter import CoverLetterGenerateRequest
from app.services.ai.cover_letter_prompts import CoverLetterContext
from app.services.job_matching import JobRecord
from app.services.scraping.normalizer import html_to_text

PROFILE_BUDGET = 1500
EXPERIENCES_BUDGET = 5000
SKILLS_BUDGET = 1200
RESUME_BUDGET = 2500
JOB_DESCRIPTION_BUDGET = 6000
JOB_REQUIREMENTS_BUDGET = 800
MAX_SKILLS = 60


@dataclass(frozen=True)
class JobTarget:
    """Poste vise, quelle que soit sa provenance : offre en base, offre du corpus de recommandations, saisie."""

    title: str
    company_name: Optional[str] = None
    location: Optional[str] = None
    contract_type: Optional[str] = None
    description: Optional[str] = None
    requirements: Optional[str] = None
    skills: List[str] = field(default_factory=list)
    experience_level: Optional[str] = None
    education_level: Optional[str] = None
    source_url: Optional[str] = None
    offer_id: Optional[int] = None


def target_from_offer(offer: JobOffer) -> JobTarget:
    text = offer.description_text or html_to_text(offer.description_html)
    return JobTarget(
        title=offer.title,
        company_name=offer.company_name,
        location=offer.location,
        contract_type=offer.contract_type,
        description=truncate(text, JOB_DESCRIPTION_BUDGET) if text else None,
        skills=list(offer.skills),
        experience_level=offer.experience_level,
        education_level=offer.education_level,
        source_url=offer.source_url,
        offer_id=offer.id,
    )


def target_from_record(record: JobRecord) -> JobTarget:
    return JobTarget(
        title=record.job_title,
        company_name=record.company,
        location=record.location,
        contract_type=record.contract_type,
        description=truncate(record.description, JOB_DESCRIPTION_BUDGET) if record.description else None,
        requirements=truncate(record.requirements, JOB_REQUIREMENTS_BUDGET) if record.requirements else None,
        skills=list(record.required_skills),
        experience_level=record.experience_level,
        education_level=record.education_level,
        source_url=record.job_url or None,
    )


def target_from_params(params: CoverLetterGenerateRequest) -> JobTarget:
    """Saisie du candidat (candidature spontanee) : donnee non verifiee, deja bornee par le schema."""
    return JobTarget(
        title=params.job_title or "",
        company_name=params.company_name,
        description=params.job_context,
        source_url=params.job_url,
    )


def truncate(text: str, limit: int) -> str:
    """Coupe a `limit` caracteres en preferant une fin de mot, avec une ellipse si coupe."""
    if len(text) <= limit:
        return text
    cut = text[: limit - 1]
    space = cut.rfind(" ")
    return (cut[:space] if space > limit * 0.7 else cut).rstrip() + "…"


def _join_budget(lines: List[str], limit: int) -> Optional[str]:
    """Assemble des lignes entieres tant que le budget le permet (jamais de ligne coupee a moitie)."""
    kept: List[str] = []
    used = 0
    for line in lines:
        if used + len(line) + 1 > limit:
            break
        kept.append(line)
        used += len(line) + 1
    if not kept and lines:
        kept = [truncate(lines[0], limit)]
    return "\n".join(kept) or None


def _year(value: Optional[date]) -> Optional[str]:
    return str(value.year) if value else None


def _period(start: Optional[date], end: Optional[date], is_current: bool) -> str:
    start_year, end_year = _year(start), _year(end)
    if is_current:
        return "depuis {0}".format(start_year) if start_year else "en cours"
    if start_year and end_year:
        return start_year if start_year == end_year else "{0}-{1}".format(start_year, end_year)
    return start_year or end_year or ""


def _profile(cv: Cv) -> Optional[str]:
    full_name = " ".join(part for part in (cv.first_name, cv.last_name) if part)
    lines = [
        "Nom : {0}".format(full_name) if full_name else "",
        "Titre : {0}".format(cv.headline) if cv.headline else "",
        "Poste vise : {0}".format(cv.target_job_title) if cv.target_job_title else "",
        "Annees d'experience : {0}".format(cv.years_experience) if cv.years_experience is not None else "",
        "Resume : {0}".format(cv.professional_summary) if cv.professional_summary else "",
        "Objectif : {0}".format(cv.professional_objective) if cv.professional_objective else "",
    ]
    return truncate("\n".join(line for line in lines if line), PROFILE_BUDGET) or None


def _experiences(cv: Cv) -> Optional[str]:
    lines: List[str] = []
    for exp in sorted(cv.experiences, key=lambda item: item.order_index):
        period = _period(exp.start_date, exp.end_date, exp.is_current)
        head = "- {0} chez {1}".format(exp.job_title, exp.company) + (" ({0})".format(period) if period else "")
        details = [
            exp.description or "",
            "Missions : {0}".format("; ".join(exp.missions)) if exp.missions else "",
            "Realisations : {0}".format("; ".join(exp.achievements)) if exp.achievements else "",
            "Technologies : {0}".format(", ".join(exp.technologies)) if exp.technologies else "",
        ]
        lines.append(truncate(" | ".join([head] + [detail for detail in details if detail]), 900))
    for project in sorted(cv.projects, key=lambda item: item.order_index):
        details = [project.description or "", "Technologies : {0}".format(", ".join(project.technologies)) if project.technologies else ""]
        entry = "- Projet {0}".format(project.name) + (" : " + " | ".join(d for d in details if d) if any(details) else "")
        lines.append(truncate(entry, 500))
    return _join_budget(lines, EXPERIENCES_BUDGET)


def _skills(cv: Cv) -> Optional[str]:
    parts: List[str] = []
    skills = sorted(cv.skills, key=lambda item: item.order_index)[:MAX_SKILLS]
    if skills:
        parts.append("Competences : " + ", ".join(
            "{0} ({1})".format(skill.name, skill.level) if skill.level else skill.name for skill in skills
        ))
    if cv.languages:
        parts.append("Langues : " + ", ".join(
            "{0} ({1})".format(lang.name, lang.level) if lang.level else lang.name for lang in cv.languages
        ))
    if cv.certifications:
        parts.append("Certifications : " + ", ".join(
            "{0} ({1})".format(cert.name, cert.issuer) if cert.issuer else cert.name for cert in cv.certifications
        ))
    return truncate("\n".join(parts), SKILLS_BUDGET) or None


def _resume_rest(cv: Cv) -> Optional[str]:
    """Formations : le reste du CV hors profil, competences et experiences (pas de doublon dans le prompt)."""
    lines: List[str] = []
    for edu in sorted(cv.education_entries, key=lambda item: item.order_index):
        field = " en {0}".format(edu.field_of_study) if edu.field_of_study else ""
        period = _period(edu.start_date, edu.end_date, edu.is_current)
        lines.append(
            truncate(
                "- {0}{1}, {2}".format(edu.degree, field, edu.institution) + (" ({0})".format(period) if period else ""),
                400,
            )
        )
    return _join_budget(lines, RESUME_BUDGET)


def _requirements(target: JobTarget) -> Optional[str]:
    parts = [
        target.requirements or "",
        "Competences : {0}".format(", ".join(target.skills)) if target.skills else "",
        "Experience : {0}".format(target.experience_level) if target.experience_level else "",
        "Formation : {0}".format(target.education_level) if target.education_level else "",
    ]
    return truncate("; ".join(part for part in parts if part), JOB_REQUIREMENTS_BUDGET) or None


def build_context(
    cv: Optional[Cv], target: JobTarget, params: CoverLetterGenerateRequest
) -> CoverLetterContext:
    """Contexte d'une generation : poste vise + CV (s'il existe) + parametres choisis par le candidat."""
    return CoverLetterContext(
        job_title=target.title,
        company_name=target.company_name,
        job_description=target.description,
        job_requirements=_requirements(target),
        contract_type=target.contract_type,
        letter_type=params.letter_type,
        tone=params.tone,
        language=params.language,
        length=params.length,
        motivation=params.motivation,
        additional_instructions=params.additional_instructions,
        candidate_profile=_profile(cv) if cv else None,
        candidate_experiences=_experiences(cv) if cv else None,
        candidate_skills=_skills(cv) if cv else None,
        candidate_resume=_resume_rest(cv) if cv else None,
    )


def sender_snapshot(cv: Cv) -> Dict[str, Optional[str]]:
    """Coordonnees du candidat figees dans la lettre : ajoutees par le code, jamais produites par le modele."""
    full_name = " ".join(part for part in (cv.first_name, cv.last_name) if part) or None
    location = " ".join(part for part in (cv.postal_code, cv.city) if part) or None
    return {
        "full_name": full_name,
        "email": cv.email,
        "phone": cv.phone,
        "address": cv.address,
        "location": location,
        "city": cv.city,
        "country": cv.country,
    }
