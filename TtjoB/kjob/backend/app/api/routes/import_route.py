import io
import json
import pandas as pd
from fastapi import APIRouter, UploadFile, File, HTTPException
from scraper.database import save_jobs

router = APIRouter()

@router.post("/upload")
async def upload_import_file(file: UploadFile = File(...)):
    filename = file.filename.lower()
    try:
        if filename.endswith(".json"):
            contents = await file.read()
            jobs = json.loads(contents.decode("utf-8"))
        elif filename.endswith(".csv"):
            contents = await file.read()
            df = pd.read_csv(io.BytesIO(contents))
            # replace NaN with None/empty string for safety
            df = df.where(pd.notnull(df), None)
            jobs = df.to_dict(orient="records")
        else:
            raise HTTPException(status_code=400, detail="Format de fichier non supporté. Veuillez uploader un fichier .csv ou .json")

        if not isinstance(jobs, list):
            raise HTTPException(status_code=400, detail="Le contenu du fichier doit être une liste d'offres d'emploi.")

        inserted, dups, logs = save_jobs(jobs)
        return {
            "inserted": inserted,
            "dups": dups,
            "logs": logs
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Erreur d'importation : {str(e)}")
