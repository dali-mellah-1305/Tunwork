from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
import math

from app.api.dependencies import get_db
from app.database.models import Job
from app.schemas.job import JobListResponse, JobResponse, JobMetadataResponse

router = APIRouter()

@router.get("", response_model=JobListResponse)
def get_jobs(
    search: Optional[str] = None,
    source: Optional[str] = None,
    contract_type: Optional[str] = None,
    location: Optional[str] = None,
    industry: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=50, ge=1, le=5000),
    db: Session = Depends(get_db)
):
    query = db.query(Job)
    
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (Job.title.ilike(search_term)) |
            (Job.company.ilike(search_term)) |
            (Job.description_full.ilike(search_term))
        )
    
    if source:
        query = query.filter(Job.source == source)
        
    if contract_type:
        query = query.filter(Job.contract_type == contract_type)
        
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
        
    if industry:
        query = query.filter(Job.industry.ilike(f"%{industry}%"))

    total = query.count()
    total_pages = math.ceil(total / per_page) if total > 0 else 1
    
    # Apply pagination and sorting (newest first)
    jobs = query.order_by(Job.date.desc(), Job.scraped_at.desc()).offset((page - 1) * per_page).limit(per_page).all()
    
    return JobListResponse(
        jobs=[JobResponse.model_validate(job) for job in jobs],
        total=total,
        page=page,
        per_page=per_page,
        total_pages=total_pages
    )

@router.get("/metadata", response_model=JobMetadataResponse)
def get_jobs_metadata(db: Session = Depends(get_db)):
    sources = [r[0] for r in db.query(Job.source).distinct().all() if r[0]]
    contract_types = [r[0] for r in db.query(Job.contract_type).distinct().all() if r[0]]
    industries = [r[0] for r in db.query(Job.industry).distinct().all() if r[0]]
    
    locations_raw = [r[0] for r in db.query(Job.location).distinct().all() if r[0]]
    locations_set = set()
    for loc in locations_raw:
        if loc:
            # Clean location, e.g., "Tunis, Tunisie" -> "Tunis"
            parts = loc.split(",")
            city = parts[0].split("-")[0].strip()
            if city:
                locations_set.add(city)
                
    return JobMetadataResponse(
        sources=sorted(sources),
        contract_types=sorted(contract_types),
        locations=sorted(list(locations_set)),
        industries=sorted(industries)
    )

@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: str, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job offer not found")
    return JobResponse.model_validate(job)
