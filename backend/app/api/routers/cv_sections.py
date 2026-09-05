"""Routes de remplacement en masse des sections repetables d'un CV."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.api.deps import get_current_user
from app.database import get_db
from app.models_mongo.user import User
from app.schemas.cv_custom_section import CvCustomSectionRead, CvCustomSectionWrite
from app.schemas.cv_sections import (
    CvCertificationRead,
    CvCertificationWrite,
    CvEducationRead,
    CvEducationWrite,
    CvExperienceRead,
    CvExperienceWrite,
    CvLanguageRead,
    CvLanguageWrite,
    CvProjectRead,
    CvProjectWrite,
    CvSkillRead,
    CvSkillWrite,
)
from app.services import cv_section_service, cv_service

router = APIRouter(prefix="/cv", tags=["cv-sections"])


def _get_owned_cv(db: Database, cv_id: int, current_user: User):
    try:
        return cv_service.get_cv_owned(db, cv_id, current_user.id)
    except cv_service.CvNotFoundError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CV introuvable.")


@router.put("/{cv_id}/experiences", response_model=List[CvExperienceRead], summary="Remplacer les experiences")
def replace_experiences(
    cv_id: int,
    payload: List[CvExperienceWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvExperienceRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_experiences(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put("/{cv_id}/education", response_model=List[CvEducationRead], summary="Remplacer les formations")
def replace_education(
    cv_id: int,
    payload: List[CvEducationWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvEducationRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_education(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put("/{cv_id}/skills", response_model=List[CvSkillRead], summary="Remplacer les competences")
def replace_skills(
    cv_id: int,
    payload: List[CvSkillWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvSkillRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_skills(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put("/{cv_id}/languages", response_model=List[CvLanguageRead], summary="Remplacer les langues")
def replace_languages(
    cv_id: int,
    payload: List[CvLanguageWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvLanguageRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_languages(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put(
    "/{cv_id}/certifications", response_model=List[CvCertificationRead], summary="Remplacer les certifications"
)
def replace_certifications(
    cv_id: int,
    payload: List[CvCertificationWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvCertificationRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_certifications(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put("/{cv_id}/projects", response_model=List[CvProjectRead], summary="Remplacer les projets")
def replace_projects(
    cv_id: int,
    payload: List[CvProjectWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvProjectRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_projects(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows


@router.put(
    "/{cv_id}/custom-sections",
    response_model=List[CvCustomSectionRead],
    summary="Remplacer les sections personnalisees",
)
def replace_custom_sections(
    cv_id: int,
    payload: List[CvCustomSectionWrite],
    db: Database = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[CvCustomSectionRead]:
    cv = _get_owned_cv(db, cv_id, current_user)
    rows = cv_section_service.replace_custom_sections(db, cv.id, payload)
    cv_service.touch(db, cv)
    return rows
