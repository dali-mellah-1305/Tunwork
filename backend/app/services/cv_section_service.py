"""Remplacement en masse des sections repetables d'un CV.

Chaque section (experiences, formations, ...) est entierement remplacee a
chaque sauvegarde : les lignes existantes sont supprimees puis recreees dans
l'ordre recu (`order_index` = position dans le tableau). Rien d'autre ne
referme ces lignes par cle etrangere, donc la perte de stabilite des `id`
entre deux sauvegardes n'a pas d'impact cote donnees ; le frontend doit en
revanche s'appuyer sur des identifiants generes cote client (jamais l'id
serveur) pour ses cles de liste / drag-and-drop.
"""

from typing import List, Sequence, Type, TypeVar

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models.cv_custom_section import CvCustomSection, CvCustomSectionEntry
from app.models.cv_section_items import (
    CvCertification,
    CvEducation,
    CvExperience,
    CvLanguage,
    CvProject,
    CvSkill,
)
from app.schemas.cv_custom_section import CvCustomSectionWrite
from app.schemas.cv_sections import (
    CvCertificationWrite,
    CvEducationWrite,
    CvExperienceWrite,
    CvLanguageWrite,
    CvProjectWrite,
    CvSkillWrite,
)

ModelT = TypeVar("ModelT")


def _replace_section_items(
    db: Session, model_cls: Type[ModelT], cv_id: int, items: Sequence[BaseModel]
) -> List[ModelT]:
    db.query(model_cls).filter(model_cls.cv_id == cv_id).delete(synchronize_session=False)
    db.flush()

    rows: List[ModelT] = []
    for index, item in enumerate(items):
        row = model_cls(cv_id=cv_id, order_index=index, **item.model_dump())
        db.add(row)
        rows.append(row)

    db.commit()
    for row in rows:
        db.refresh(row)
    return rows


def replace_experiences(db: Session, cv_id: int, items: Sequence[CvExperienceWrite]) -> List[CvExperience]:
    return _replace_section_items(db, CvExperience, cv_id, items)


def replace_education(db: Session, cv_id: int, items: Sequence[CvEducationWrite]) -> List[CvEducation]:
    return _replace_section_items(db, CvEducation, cv_id, items)


def replace_skills(db: Session, cv_id: int, items: Sequence[CvSkillWrite]) -> List[CvSkill]:
    return _replace_section_items(db, CvSkill, cv_id, items)


def replace_languages(db: Session, cv_id: int, items: Sequence[CvLanguageWrite]) -> List[CvLanguage]:
    return _replace_section_items(db, CvLanguage, cv_id, items)


def replace_certifications(db: Session, cv_id: int, items: Sequence[CvCertificationWrite]) -> List[CvCertification]:
    return _replace_section_items(db, CvCertification, cv_id, items)


def replace_projects(db: Session, cv_id: int, items: Sequence[CvProjectWrite]) -> List[CvProject]:
    return _replace_section_items(db, CvProject, cv_id, items)


def replace_custom_sections(
    db: Session, cv_id: int, sections: Sequence[CvCustomSectionWrite]
) -> List[CvCustomSection]:
    """Remplace les sections personnalisees et leurs elements en une seule passe."""
    existing_ids = [
        row_id
        for (row_id,) in db.query(CvCustomSection.id).filter(CvCustomSection.cv_id == cv_id).all()
    ]
    if existing_ids:
        db.query(CvCustomSectionEntry).filter(
            CvCustomSectionEntry.custom_section_id.in_(existing_ids)
        ).delete(synchronize_session=False)
    db.query(CvCustomSection).filter(CvCustomSection.cv_id == cv_id).delete(synchronize_session=False)
    db.flush()

    rows: List[CvCustomSection] = []
    for section_index, section in enumerate(sections):
        section_row = CvCustomSection(
            cv_id=cv_id,
            order_index=section_index,
            kind=section.kind,
            title=section.title,
            is_visible=section.is_visible,
        )
        db.add(section_row)
        db.flush()

        for entry_index, entry in enumerate(section.entries):
            db.add(CvCustomSectionEntry(custom_section_id=section_row.id, order_index=entry_index, **entry.model_dump()))

        rows.append(section_row)

    db.commit()
    for row in rows:
        db.refresh(row)
        for entry in row.entries:
            db.refresh(entry)
    return rows
