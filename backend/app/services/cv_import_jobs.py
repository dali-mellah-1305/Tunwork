"""Jobs d'import de CV : traitement en tache de fond, statut et resultat dans MongoDB.

POST /api/cv/import/jobs cree un job (`queued`) et rend la main aussitot ; le
pipeline (extraction, OCR, LLM) s'execute dans un pool de threads borne, hors
de la boucle async. Le brouillon valide (Pydantic) est ecrit dans la
collection `cv_import_jobs`, interrogee par GET /api/cv/import/jobs/{job_id}.

Echeance : `deadline_at` = creation + CV_IMPORT_TIMEOUT_SECONDS. Le pipeline
borne ses propres delais par le temps restant (pipeline_timing). Si un job la
depasse malgre tout (une inference OCR en cours ne s'interrompt pas), la
lecture du statut le bascule en erreur `timeout` et le resultat tardif est
ignore : les mises a jour ne s'appliquent qu'a un job encore en cours.

Le document (texte du CV compris) expire apres CV_IMPORT_JOB_TTL_HOURS (index
TTL sur `expires_at`, voir database/mongo.py).
"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional
from uuid import uuid4

from pymongo.database import Database

from app.core.config import settings

COLLECTION = "cv_import_jobs"
_ACTIVE = ("queued", "running")
# Tolerance avant de declarer un job en timeout a la lecture : laisse au
# worker le temps d'ecrire un resultat obtenu juste a l'echeance.
_DEADLINE_GRACE_SECONDS = 2.0

TIMEOUT_ERROR = {
    "status_code": 504,
    "message": (
        "L'analyse du CV a dépassé le délai maximal de {0:.0f} secondes. Réessayez, ou envoyez une "
        "version PDF exportée depuis Word (texte sélectionnable) ou DOCX, plus rapide à analyser."
    ),
    "reason": "timeout",
}

_executor: Optional[ThreadPoolExecutor] = None
_executor_lock = threading.Lock()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(value: datetime) -> datetime:
    # PyMongo relit les dates sans fuseau (UTC implicite).
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def submit(function: Callable[..., Any], *args: Any) -> None:
    """Execute `function(*args)` dans le pool de threads des imports."""
    global _executor
    with _executor_lock:
        if _executor is None:
            _executor = ThreadPoolExecutor(
                max_workers=max(1, settings.CV_IMPORT_WORKERS), thread_name_prefix="cv-import"
            )
    _executor.submit(function, *args)


def shutdown() -> None:
    global _executor
    with _executor_lock:
        executor, _executor = _executor, None
    if executor is not None:
        executor.shutdown(wait=False, cancel_futures=True)


def create(db: Database, user_id: int) -> Dict[str, Any]:
    now = _now()
    job = {
        "_id": uuid4().hex,
        "user_id": user_id,
        "status": "queued",
        "created_at": now,
        "deadline_at": now + timedelta(seconds=settings.CV_IMPORT_TIMEOUT_SECONDS),
        "expires_at": now + timedelta(hours=settings.CV_IMPORT_JOB_TTL_HOURS),
    }
    db[COLLECTION].insert_one(job)
    return job


def remaining_seconds(job: Dict[str, Any]) -> float:
    return (_aware(job["deadline_at"]) - _now()).total_seconds()


def mark_running(db: Database, job_id: str) -> bool:
    result = db[COLLECTION].update_one(
        {"_id": job_id, "status": "queued"}, {"$set": {"status": "running", "started_at": _now()}}
    )
    return result.modified_count == 1


def complete(db: Database, job_id: str, result: Dict[str, Any]) -> bool:
    outcome = db[COLLECTION].update_one(
        {"_id": job_id, "status": {"$in": list(_ACTIVE)}},
        {"$set": {"status": "done", "result": result, "finished_at": _now()}},
    )
    return outcome.modified_count == 1


def fail(db: Database, job_id: str, error: Dict[str, Any]) -> bool:
    outcome = db[COLLECTION].update_one(
        {"_id": job_id, "status": {"$in": list(_ACTIVE)}},
        {"$set": {"status": "error", "error": error, "finished_at": _now()}},
    )
    return outcome.modified_count == 1


def set_timings(db: Database, job_id: str, timings: Dict[str, int]) -> None:
    db[COLLECTION].update_one({"_id": job_id}, {"$set": {"timings": timings}})


def timeout_error() -> Dict[str, Any]:
    error = dict(TIMEOUT_ERROR)
    error["message"] = error["message"].format(settings.CV_IMPORT_TIMEOUT_SECONDS)
    return error


def get(db: Database, job_id: str, user_id: int) -> Optional[Dict[str, Any]]:
    """Job de l'utilisateur (None sinon) ; un job actif hors delai passe en `timeout`."""
    job = db[COLLECTION].find_one({"_id": job_id, "user_id": user_id})
    if job is None:
        return None
    if job["status"] in _ACTIVE and remaining_seconds(job) < -_DEADLINE_GRACE_SECONDS:
        fail(db, job_id, timeout_error())
        job = db[COLLECTION].find_one({"_id": job_id, "user_id": user_id})
    return job
