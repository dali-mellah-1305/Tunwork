"""Same-origin write checks and shared Mongo-backed rate limits."""

from datetime import timedelta

from fastapi import Depends, HTTPException, Request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.database import get_db
from app.services.subscription_service import utcnow


def billing_csrf(request: Request):
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    origin = request.headers.get("origin")
    allowed = {settings.BILLING_PUBLIC_URL.rstrip("/"), *settings.cors_origins}
    if origin and origin not in allowed:
        raise HTTPException(403, "Origine de la requête refusée.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Requête intersite refusée.")
    # Custom header cannot be sent by a cross-site form. Cross-origin JS needs
    # a successful CORS preflight; allowed origins are explicit, never '*'.
    if request.headers.get("x-billing-request") != "1":
        raise HTTPException(403, "En-tête de protection CSRF manquant.")


def rate_limit(db, key, limit, seconds=60):
    now = utcnow()
    bucket = int(now.timestamp()) // seconds
    document_id = f"{key}:{bucket}"
    try:
        state = db.billing_rate_limits.find_one_and_update({"_id": document_id},
            {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": now + timedelta(seconds=seconds * 2)}},
            upsert=True, return_document=ReturnDocument.AFTER)
    except DuplicateKeyError:
        state = db.billing_rate_limits.find_one_and_update({"_id": document_id}, {"$inc": {"count": 1}}, return_document=ReturnDocument.AFTER)
    if state["count"] > limit:
        raise HTTPException(429, "Trop de requêtes. Réessayez dans une minute.", headers={"Retry-After": str(seconds)})


def public_rate_limit(request: Request, db=Depends(get_db)):
    # No trust in client-supplied X-Forwarded-For. Per-account limits are added
    # after authentication; deploy an edge IP limiter for the public callback.
    rate_limit(db, "public:" + (request.client.host if request.client else "unknown"), 240)
