from pydantic import BaseModel
from typing import List, Optional

class JobResponse(BaseModel):
    id: str
    title: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    date: Optional[str] = None
    contract_type: Optional[str] = None
    salary: Optional[str] = None
    industry: Optional[str] = None
    experience: Optional[str] = None
    education_level: Optional[str] = None
    reference: Optional[str] = None
    availability: Optional[str] = None
    description_full: Optional[str] = None
    url: Optional[str] = None
    source: Optional[str] = None
    scraped_at: Optional[str] = None

    class Config:
        from_attributes = True

class JobListResponse(BaseModel):
    jobs: List[JobResponse]
    total: int
    page: int
    per_page: int
    total_pages: int

class JobMetadataResponse(BaseModel):
    sources: List[str]
    contract_types: List[str]
    locations: List[str]
    industries: List[str]
