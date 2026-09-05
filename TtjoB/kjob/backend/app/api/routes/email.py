from fastapi import APIRouter, HTTPException
from app.schemas.scraping import EmailConfig
from app.services.mailer_service import mailer_service

router = APIRouter()

@router.post("/send-it-jobs")
def send_it_jobs_email_endpoint(config: EmailConfig):
    success, msg = mailer_service.send_it_jobs(max_jobs=config.max_jobs)
    if not success:
        raise HTTPException(status_code=400, detail=msg)
    return {"message": msg}
