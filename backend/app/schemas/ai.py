"""Schemas des routes IA."""

from typing import Annotated, List, Literal, Optional

from pydantic import BaseModel, Field, StringConstraints

TEXT_MAX_LENGTH = 3000
CONTEXT_MAX_LENGTH = 500
JOB_DESCRIPTION_MAX_LENGTH = 5000
LIST_MAX_ITEMS = 20
LIST_ITEM_MAX_LENGTH = 500

ListItem = Annotated[str, StringConstraints(max_length=LIST_ITEM_MAX_LENGTH)]

SummaryStyle = Literal["professionnel", "concis", "moderne", "dynamique", "management", "technique"]
RewriteAction = Literal["reformulate", "shorten", "professional", "fix_spelling", "ats_optimize"]


class AiStatus(BaseModel):
    """Indique si le service IA est configure (cle presente), pas s'il est joignable."""

    configured: bool


class AiSummaryRequest(BaseModel):
    cv_id: int
    style: SummaryStyle = "professionnel"


class AiRewriteRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=TEXT_MAX_LENGTH)
    action: RewriteAction
    context: Optional[str] = Field(None, max_length=CONTEXT_MAX_LENGTH)


class AiExperienceImproveRequest(BaseModel):
    job_title: str = Field(..., max_length=150)
    company: str = Field(..., max_length=150)
    description: str = Field(default="", max_length=TEXT_MAX_LENGTH)
    missions: Optional[List[ListItem]] = Field(None, max_length=LIST_MAX_ITEMS)
    achievements: Optional[List[ListItem]] = Field(None, max_length=LIST_MAX_ITEMS)


class AiSuggestionResponse(BaseModel):
    suggestion: str
