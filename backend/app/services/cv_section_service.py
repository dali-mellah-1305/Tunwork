"""Remplacement en masse des sections repetables d'un CV.

Chaque section (experiences, formations, ...) est entierement remplacee a
chaque sauvegarde : le tableau imbrique correspondant est ecrase par le
nouveau contenu recu, dans l'ordre du payload (`order_index` = position dans
le tableau). Le frontend s'appuie sur des identifiants generes cote client
(jamais l'`id` renvoye par l'API, reconstruit ici depuis la position) pour
ses cles de liste / drag-and-drop - voir `app/models_mongo/cv.py`.
"""

from typing import List, Sequence, Type, TypeVar

from pydantic import BaseModel
from pymongo.database import Database

from app.models_mongo.cv import (
    CvCertification,
    CvCustomSection,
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
    db: Database, field_name: str, model_cls: Type[ModelT], cv_id: int, items: Sequence[BaseModel]
) -> List[ModelT]:
    # `mode="json"` : BSON n'a pas de type "date sans heure", seulement
    # `datetime` - serialiser en ISO (`YYYY-MM-DD`) evite une erreur d'encodage
    # sur les champs `date` (start_date, issue_date, ...). Relu tel quel par
    # Pydantic au chargement (`CvExperience.from_embedded`, etc.).
    stored = [{**item.model_dump(mode="json"), "order_index": index} for index, item in enumerate(items)]
    db.cvs.update_one({"_id": cv_id}, {"$set": {field_name: stored}})
    return [model_cls.from_embedded(row) for row in stored]


def replace_experiences(db: Database, cv_id: int, items: Sequence[CvExperienceWrite]) -> List[CvExperience]:
    return _replace_section_items(db, "experiences", CvExperience, cv_id, items)


def replace_education(db: Database, cv_id: int, items: Sequence[CvEducationWrite]) -> List[CvEducation]:
    return _replace_section_items(db, "education_entries", CvEducation, cv_id, items)


def replace_skills(db: Database, cv_id: int, items: Sequence[CvSkillWrite]) -> List[CvSkill]:
    return _replace_section_items(db, "skills", CvSkill, cv_id, items)


def replace_languages(db: Database, cv_id: int, items: Sequence[CvLanguageWrite]) -> List[CvLanguage]:
    return _replace_section_items(db, "languages", CvLanguage, cv_id, items)


def replace_certifications(db: Database, cv_id: int, items: Sequence[CvCertificationWrite]) -> List[CvCertification]:
    return _replace_section_items(db, "certifications", CvCertification, cv_id, items)


def replace_projects(db: Database, cv_id: int, items: Sequence[CvProjectWrite]) -> List[CvProject]:
    return _replace_section_items(db, "projects", CvProject, cv_id, items)


def replace_custom_sections(
    db: Database, cv_id: int, sections: Sequence[CvCustomSectionWrite]
) -> List[CvCustomSection]:
    """Remplace les sections personnalisees et leurs elements en une seule passe."""
    stored = []
    for section_index, section in enumerate(sections):
        entries = [
            {**entry.model_dump(mode="json"), "order_index": entry_index}
            for entry_index, entry in enumerate(section.entries)
        ]
        stored.append(
            {
                "kind": section.kind,
                "title": section.title,
                "is_visible": section.is_visible,
                "order_index": section_index,
                "entries": entries,
            }
        )

    db.cvs.update_one({"_id": cv_id}, {"$set": {"custom_sections": stored}})
    return [CvCustomSection.from_embedded(row) for row in stored]
