from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.schemas.scraping import ScrapingConfig, ScrapingStatus
from app.services.scraper_service import scraper_service

router = APIRouter()

@router.post("/start")
def start_scraping(config: ScrapingConfig):
    if scraper_service.is_running:
        raise HTTPException(status_code=409, detail="Le scraping est déjà en cours d'exécution.")
    try:
        scraper_service.start(config)
        return {"message": "Le scraping a démarré avec succès."}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/stop")
def stop_scraping():
    if not scraper_service.is_running:
        return {"message": "Le scraping n'est pas actif."}
    scraper_service.stop()
    return {"message": "Demande d'arrêt envoyée."}

@router.get("/status", response_model=ScrapingStatus)
def get_scraping_status():
    status_data = scraper_service.get_status()
    return ScrapingStatus(
        status=status_data["status"],
        logs=status_data["logs"],
        inserted=status_data["inserted"],
        dups=status_data["dups"],
        sources_used=status_data["sources_used"]
    )

@router.get("/logs")
def get_scraping_logs():
    return scraper_service.get_logs()
