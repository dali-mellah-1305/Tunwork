import io
import json
import pandas as pd
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from app.api.dependencies import get_db
from app.database.models import Job

router = APIRouter()

def get_jobs_dataframe(db: Session) -> pd.DataFrame:
    jobs = db.query(Job).all()
    if not jobs:
        return pd.DataFrame()
    data = [job.to_dict() for job in jobs]
    df = pd.DataFrame(data)
    cols_order = [
        "title", "company", "date", "contract_type", "location", 
        "salary", "industry", "experience", "education_level", 
        "reference", "availability", "description_full", "url", "source", "scraped_at"
    ]
    cols = [c for c in cols_order if c in df.columns]
    cols.extend([c for c in df.columns if c not in cols])
    return df[cols]

@router.get("/csv")
def export_csv(db: Session = Depends(get_db)):
    df = get_jobs_dataframe(db)
    stream = io.StringIO()
    df.to_csv(stream, index=False, encoding="utf-8-sig")
    response = StreamingResponse(iter([stream.getvalue()]), media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=quickhire_jobs.csv"
    return response

@router.get("/json")
def export_json(db: Session = Depends(get_db)):
    jobs = db.query(Job).all()
    data = [job.to_dict() for job in jobs]
    json_str = json.dumps(data, indent=2, ensure_ascii=False)
    response = StreamingResponse(iter([json_str]), media_type="application/json")
    response.headers["Content-Disposition"] = "attachment; filename=quickhire_jobs.json"
    return response

@router.get("/excel")
def export_excel(db: Session = Depends(get_db)):
    df = get_jobs_dataframe(db)
    stream = io.BytesIO()
    with pd.ExcelWriter(stream, engine="openpyxl") as writer:
        df.to_excel(writer, index=False)
    stream.seek(0)
    response = StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response.headers["Content-Disposition"] = "attachment; filename=quickhire_jobs.xlsx"
    return response
