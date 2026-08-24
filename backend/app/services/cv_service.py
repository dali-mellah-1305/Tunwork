"""Logique metier du CV : CRUD, duplication, score de completude.

Les routes restent fines : toute la logique est centralisee ici, comme pour
`auth_service`.
"""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import inspect as sa_inspect
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.cv import Cv
from app.models.cv_custom_section import CvCustomSection, CvCustomSectionEntry
from app.models.cv_section_items import (
    CvCertification,
    CvEducation,
    CvExperience,
    CvLanguage,
    CvProject,
    CvSkill,
)
from app.schemas.cv import DEFAULT_SECTIONS_ORDER, CvCreate, CvListItem, CvRead, CvUpdate, DesignSettings

COMPLETENESS_WEIGHTS = {
    "contact": 15,
    "headline": 10,
    "summary": 15,
    "experiences": 20,
    "education": 15,
    "skills": 15,
    "languages": 10,
}

_REPEATABLE_RELATIONSHIPS = (
    "experiences",
    "education_entries",
    "skills",
    "languages",
    "certifications",
    "projects",
)


class CvError(Exception):
    """Erreur metier liee aux CV."""


class CvNotFoundError(CvError):
    """Le CV demande n'existe pas ou n'appartient pas a l'utilisateur."""


def _eager_load_options():
    return (
        selectinload(Cv.experiences),
        selectinload(Cv.education_entries),
        selectinload(Cv.skills),
        selectinload(Cv.languages),
        selectinload(Cv.certifications),
        selectinload(Cv.projects),
        selectinload(Cv.custom_sections).selectinload(CvCustomSection.entries),
    )


def list_cvs(db: Session, user_id: int) -> List[Cv]:
    """Liste les CV d'un utilisateur, du plus recemment modifie au plus ancien."""
    stmt = (
        select(Cv)
        .where(Cv.user_id == user_id)
        .order_by(Cv.updated_at.desc())
        .options(*_eager_load_options())
    )
    return list(db.execute(stmt).unique().scalars().all())


def get_cv_owned(db: Session, cv_id: int, user_id: int) -> Cv:
    """Recupere un CV appartenant a l'utilisateur, sans charger ses sections.

    Reserve aux operations qui n'ont besoin que de verifier la propriete
    (ex : remplacement en masse d'une section) : charger les sections ici
    les ferait entrer dans la map d'identite de la session juste avant
    qu'elles soient supprimees puis recreees, ce qui declenche des
    avertissements SQLAlchemy inutiles en cas de reutilisation d'id (SQLite).

    Leve `CvNotFoundError` si le CV n'existe pas OU appartient a un autre
    utilisateur : on ne distingue jamais les deux cas cote client, afin de ne
    pas reveler l'existence de CV d'autrui (meme convention que l'auth).
    """
    stmt = select(Cv).where(Cv.id == cv_id, Cv.user_id == user_id)
    cv = db.execute(stmt).scalar_one_or_none()
    if cv is None:
        raise CvNotFoundError(cv_id)
    return cv


def get_cv_or_404(db: Session, cv_id: int, user_id: int) -> Cv:
    """Recupere un CV appartenant a l'utilisateur, avec ses sections chargees.

    Leve `CvNotFoundError` si le CV n'existe pas OU appartient a un autre
    utilisateur : on ne distingue jamais les deux cas cote client, afin de ne
    pas reveler l'existence de CV d'autrui (meme convention que l'auth).
    """
    stmt = select(Cv).where(Cv.id == cv_id, Cv.user_id == user_id).options(*_eager_load_options())
    cv = db.execute(stmt).unique().scalar_one_or_none()
    if cv is None:
        raise CvNotFoundError(cv_id)
    return cv


def create_cv(db: Session, user_id: int, payload: CvCreate) -> Cv:
    """Cree un CV vierge pour l'utilisateur."""
    cv = Cv(
        user_id=user_id,
        name=payload.name,
        language=payload.language,
        other_links=[],
        visible_optional_fields=[],
        design_settings=DesignSettings().model_dump(),
        sections_order=list(DEFAULT_SECTIONS_ORDER),
        hidden_sections=[],
    )
    db.add(cv)
    db.commit()
    db.refresh(cv)
    return cv


def update_cv(db: Session, cv: Cv, payload: CvUpdate) -> Cv:
    """Applique une mise a jour partielle des champs plats du CV."""
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(cv, field, value)
    db.commit()
    db.refresh(cv)
    return cv


def touch(db: Session, cv: Cv) -> None:
    """Marque le CV comme modifie (par ex. apres remplacement d'une section enfant).

    Les sections repetables sont dans des tables distinctes : les modifier ne
    met pas a jour `cvs.updated_at` automatiquement, alors que la liste du
    tableau de bord trie et affiche justement cette date.
    """
    cv.updated_at = datetime.now(timezone.utc)
    db.add(cv)
    db.commit()


def delete_cv(db: Session, cv: Cv) -> None:
    db.delete(cv)
    db.commit()


def _clone_row(source, model_cls, *, exclude):
    mapper = sa_inspect(source).mapper
    data = {
        column.key: getattr(source, column.key)
        for column in mapper.column_attrs
        if column.key not in exclude
    }
    return model_cls(**data)


_CHILD_ROW_EXCLUDE = {"id", "cv_id", "created_at", "updated_at"}


def duplicate_cv(db: Session, cv: Cv, new_name: Optional[str] = None) -> Cv:
    """Duplique un CV et l'integralite de ses sections (copie profonde)."""
    clone = _clone_row(cv, Cv, exclude={"id", "user_id", "created_at", "updated_at"})
    clone.user_id = cv.user_id
    clone.name = new_name or "{0} (copie)".format(cv.name)
    db.add(clone)
    db.flush()

    model_by_relationship = {
        "experiences": CvExperience,
        "education_entries": CvEducation,
        "skills": CvSkill,
        "languages": CvLanguage,
        "certifications": CvCertification,
        "projects": CvProject,
    }
    for relationship_name, model_cls in model_by_relationship.items():
        for item in getattr(cv, relationship_name):
            child = _clone_row(item, model_cls, exclude=_CHILD_ROW_EXCLUDE)
            child.cv_id = clone.id
            db.add(child)

    for section in cv.custom_sections:
        section_clone = _clone_row(section, CvCustomSection, exclude=_CHILD_ROW_EXCLUDE)
        section_clone.cv_id = clone.id
        db.add(section_clone)
        db.flush()
        for entry in section.entries:
            entry_clone = _clone_row(
                entry, CvCustomSectionEntry, exclude={"id", "custom_section_id", "created_at", "updated_at"}
            )
            entry_clone.custom_section_id = section_clone.id
            db.add(entry_clone)

    db.commit()
    db.refresh(clone)
    return clone


def compute_completeness(cv: Cv) -> int:
    """Calcule un score de completude (0-100) a partir des sections remplies."""
    score = 0
    if cv.first_name and cv.last_name and cv.email and cv.phone:
        score += COMPLETENESS_WEIGHTS["contact"]
    if cv.headline:
        score += COMPLETENESS_WEIGHTS["headline"]
    if cv.professional_summary and len(cv.professional_summary.strip()) >= 40:
        score += COMPLETENESS_WEIGHTS["summary"]
    if cv.experiences:
        score += COMPLETENESS_WEIGHTS["experiences"]
    if cv.education_entries:
        score += COMPLETENESS_WEIGHTS["education"]
    if len(cv.skills) >= 3:
        score += COMPLETENESS_WEIGHTS["skills"]
    if cv.languages:
        score += COMPLETENESS_WEIGHTS["languages"]
    return min(score, 100)


def to_read_model(cv: Cv) -> CvRead:
    """Serialise un CV en `CvRead`, en y injectant le score de completude calcule."""
    read = CvRead.model_validate(cv)
    read.completeness_score = compute_completeness(cv)
    return read


def to_list_item(cv: Cv) -> CvListItem:
    """Serialise un CV en `CvListItem` pour la liste du tableau de bord."""
    item = CvListItem.model_validate(cv)
    item.completeness_score = compute_completeness(cv)
    return item
