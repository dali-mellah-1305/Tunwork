"""Schemas Pydantic (validation des entrees / sorties de l'API)."""

from app.schemas.auth import LoginRequest, MessageResponse
from app.schemas.cv import CvCreate, CvListItem, CvRead, CvUpdate, DesignSettings, OtherLink
from app.schemas.cv_custom_section import (
    CvCustomSectionEntryRead,
    CvCustomSectionEntryWrite,
    CvCustomSectionRead,
    CvCustomSectionWrite,
)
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
from app.schemas.user import UserCreate, UserRead

__all__ = [
    "LoginRequest",
    "MessageResponse",
    "UserCreate",
    "UserRead",
    "CvCreate",
    "CvUpdate",
    "CvRead",
    "CvListItem",
    "OtherLink",
    "DesignSettings",
    "CvExperienceWrite",
    "CvExperienceRead",
    "CvEducationWrite",
    "CvEducationRead",
    "CvSkillWrite",
    "CvSkillRead",
    "CvLanguageWrite",
    "CvLanguageRead",
    "CvCertificationWrite",
    "CvCertificationRead",
    "CvProjectWrite",
    "CvProjectRead",
    "CvCustomSectionWrite",
    "CvCustomSectionRead",
    "CvCustomSectionEntryWrite",
    "CvCustomSectionEntryRead",
]
