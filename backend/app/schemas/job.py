"""Schemas des offres d'emploi recommandees."""

from typing import List, Optional

from pydantic import BaseModel


class JobMatchBreakdown(BaseModel):
    skills: int
    semantic: int
    experience: int
    education: int
    location: int
    title: int


class RecommendedJob(BaseModel):
    job_title: str
    company: str
    location: Optional[str] = None
    contract_type: Optional[str] = None
    experience_level: Optional[str] = None
    education_level: Optional[str] = None
    category: Optional[str] = None
    description_excerpt: str
    required_skills: List[str]
    job_url: str
    publication_date: Optional[str] = None

    score: int
    matched_skills: List[str]
    missing_skills: List[str]
    reasons: List[str]
    breakdown: JobMatchBreakdown
