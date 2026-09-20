"""Contrat unique des propositions et sauvegardes du créateur de CV."""
from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator
from app.schemas.cv import CvUpdate
from app.schemas.cv_sections import (
    CvExperienceWrite, CvEducationWrite, CvSkillWrite, CvLanguageWrite,
    CvCertificationWrite, CvProjectWrite,
)
from app.schemas.cv_custom_section import CvCustomSectionWrite


class WorkspaceContent(CvUpdate):
    photo_data: Optional[str] = Field(None, max_length=7000000)

    @field_validator('photo_data')
    @classmethod
    def validate_photo(cls, value):
        if value:
            from app.services.cv_backup_photo import decode_photo
            decode_photo(value)
        return value

    @model_validator(mode='wrap')
    @classmethod
    def preserve_partial_fields(cls, value, handler):
        result = handler(value)
        if isinstance(value, dict):
            result.__pydantic_fields_set__.intersection_update(value.keys())
        return result

    @field_validator('name', 'status', 'language', 'design_settings', 'sections_order',
                     'hidden_sections', 'other_links', 'visible_optional_fields', 'template_id', mode='before')
    @classmethod
    def required_values(cls, value):
        if value is None:
            raise ValueError('Ce champ ne peut pas être null.')
        return value

    experiences: Optional[List[CvExperienceWrite]] = Field(None, max_length=30)
    education_entries: Optional[List[CvEducationWrite]] = Field(None, max_length=30)
    skills: Optional[List[CvSkillWrite]] = Field(None, max_length=150)
    languages: Optional[List[CvLanguageWrite]] = Field(None, max_length=30)
    certifications: Optional[List[CvCertificationWrite]] = Field(None, max_length=30)
    projects: Optional[List[CvProjectWrite]] = Field(None, max_length=30)
    custom_sections: Optional[List[CvCustomSectionWrite]] = Field(None, max_length=30)

    @field_validator('experiences', 'education_entries', 'skills', 'languages',
                     'certifications', 'projects', 'custom_sections', mode='before')
    @classmethod
    def arrays_cannot_be_null(cls, value):
        if value is None:
            raise ValueError('Une section doit être une liste, pas null.')
        return value


class WorkspaceApply(BaseModel):
    expected_updated_at: datetime
    content: WorkspaceContent


class WorkspaceGenerate(BaseModel):
    prompt: str = Field(min_length=10, max_length=20000)
    tone: Literal['professional', 'executive', 'creative', 'concise', 'impactful'] = 'professional'
    language: Literal['fr', 'en'] = 'fr'
    one_page_fit: bool = True

    @field_validator('prompt')
    @classmethod
    def meaningful_prompt(cls, value):
        if len(value.strip()) < 10:
            raise ValueError('Décrivez votre parcours en quelques mots.')
        return value.strip()
