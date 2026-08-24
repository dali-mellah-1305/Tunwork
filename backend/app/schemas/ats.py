"""Schemas de l'analyse ATS."""

from typing import List, Optional

from pydantic import BaseModel, Field


class AtsAnalysisRequest(BaseModel):
    job_description: Optional[str] = Field(None, max_length=5000)


class AtsAnalysisResponse(BaseModel):
    score: int
    matched_keywords: List[str]
    missing_keywords: List[str]
    missing_sections: List[str]
    length_feedback: str
    readability_feedback: str
    has_quantified_results: bool
    chronology_consistent: bool
    recommendations: List[str]
