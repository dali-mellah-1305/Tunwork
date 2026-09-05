from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import logging

from app.core.logging import setup_logging
from app.exceptions.handlers import http_exception_handler, general_exception_handler
from app.api.routes import jobs, scraping, exports, email, import_route

app = FastAPI(
    title="QuickHire Intelligence API",
    version="2.0.0",
    description="Backend API for QuickHire job scraping and alerts dashboard"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(jobs.router, prefix="/api/jobs", tags=["Jobs"])
app.include_router(scraping.router, prefix="/api/scraping", tags=["Scraping"])
app.include_router(exports.router, prefix="/api/exports", tags=["Exports"])
app.include_router(email.router, prefix="/api/email", tags=["Email"])
app.include_router(import_route.router, prefix="/api/import", tags=["Import"])

# Register exception handlers
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

@app.on_event("startup")
async def startup_event():
    setup_logging()
    logging.info("Starting QuickHire API...")

@app.get("/health")
def health_check():
    return {"status": "ok"}
