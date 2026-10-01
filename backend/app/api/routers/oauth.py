"""Routes OAuth, même session HttpOnly que l'authentification par mot de passe."""
import secrets
from datetime import datetime, timedelta, timezone
from typing import Literal, Optional
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, EmailStr, Field
from pymongo.database import Database

from app.api.deps import _extract_token, get_current_user
from app.api.device import get_device_hash
from app.api.routers.auth import _set_auth_cookie
from app.core.config import settings
from app.core.security import create_access_token
from app.database import get_db
from app.services import auth_service, email_verification, oauth_service as oauth

router = APIRouter(prefix="/auth/oauth", tags=["OAuth"])
BROWSER_COOKIE = "tunwork_oauth_browser"
PENDING_COOKIE = "tunwork_oauth_pending"


class Start(BaseModel):
    profile_type: Literal["professional", "student"] = "professional"
    next: Optional[str] = Field(None, max_length=1000)


class EmailRequest(BaseModel):
    email: EmailStr


class EmailConfirm(EmailRequest):
    code: str = Field(..., pattern=r"^\d{6}$")


class Complete(BaseModel):
    full_name: str = Field("", max_length=120)
    accept_terms: bool = False
    password: Optional[str] = Field(None, max_length=128)


def same_origin(request: Request):
    if request.headers.get("origin") != settings.OAUTH_APP_URL.rstrip("/"):
        raise HTTPException(403, "Origine de la requête non autorisée.")


def cookie(response, name, value):
    response.set_cookie(name, value, max_age=1200, httponly=True,
                        secure=settings.AUTH_COOKIE_SECURE, samesite="lax", path="/")
    response.headers["Cache-Control"] = "no-store"


def read_pending(request, db):
    return oauth.pending(db, request.cookies.get(PENDING_COOKIE, ""), request.cookies.get(BROWSER_COOKIE, ""))


@router.get("/providers")
def providers(response: Response):
    response.headers["Cache-Control"] = "no-store"
    result = {}
    for provider in oauth.PROVIDERS:
        try:
            oauth.config(provider)
            result[provider] = True
        except HTTPException:
            result[provider] = False
    return result


@router.post("/{provider}/start", dependencies=[Depends(same_origin)])
def start(provider: str, payload: Start, request: Request, response: Response,
          db: Database = Depends(get_db), device: str = Depends(get_device_hash)):
    # Un compte connecté non étudiant ne peut pas changer son statut via le flux.
    if provider == "github" and _extract_token(request):
        oauth.check_user(get_current_user(request, db), provider)
    browser = request.cookies.get(BROWSER_COOKIE) or secrets.token_urlsafe(32)
    url = oauth.begin(db, provider, payload.profile_type, browser, device, payload.next)
    cookie(response, BROWSER_COOKIE, browser)
    return {"authorization_url": url}


@router.get("/{provider}/callback")
def callback(provider: str, request: Request, state: str = "", code: str = "", error: str = "",
             db: Database = Depends(get_db)):
    try:
        flow = oauth.consume_state(db, provider, state, request.cookies.get(BROWSER_COOKIE, ""))
        if error:
            raise HTTPException(400, "Connexion annulée. Vous pouvez réessayer.")
        if not code:
            raise HTTPException(400, "Le fournisseur n'a pas transmis de code de connexion.")
        identity = oauth.exchange(provider, code, flow)
        user = oauth.linked_user(db, identity)
        if user:
            response = RedirectResponse(settings.OAUTH_APP_URL.rstrip("/") + ("/admin" if user.is_admin else flow["next"]), status_code=303)
            _set_auth_cookie(response, create_access_token(str(user.id)))
            # Garder une éventuelle liaison en attente dans un autre onglet :
            # cette session permettra d'y confirmer le rattachement sans mot de passe.
        else:
            existing = auth_service.get_user_by_email(db, identity["email"]) if identity.get("email") else None
            if existing:
                oauth.check_user(existing, provider)
            raw = secrets.token_urlsafe(32)
            db.oauth_flows.insert_one({
                "_id": email_verification.digest(raw), "kind": "pending", "identity": identity,
                "browser": flow["browser"], "profile_type": flow["profile_type"], "device_hash": flow["device_hash"],
                "next": flow["next"], "expires_at": datetime.now(timezone.utc) + timedelta(minutes=15),
            })
            response = RedirectResponse(settings.OAUTH_APP_URL.rstrip("/") + "/oauth/complete", status_code=303)
            cookie(response, PENDING_COOKIE, raw)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
    except HTTPException as exc:
        response = RedirectResponse(settings.OAUTH_APP_URL.rstrip("/") + "/login?" + urlencode({"oauth_error": str(exc.detail)}), status_code=303)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response


@router.get("/pending")
def pending(request: Request, response: Response, db: Database = Depends(get_db)):
    flow = read_pending(request, db)
    identity = flow["identity"]
    existing = auth_service.get_user_by_email(db, identity["email"]) if identity.get("email") else None
    response.headers["Cache-Control"] = "no-store"
    return {"provider": identity["provider"], "email": identity.get("email"),
            "full_name": identity.get("full_name") or "", "profile_type": flow["profile_type"],
            "needs_link": existing is not None}


@router.post("/email/request", dependencies=[Depends(same_origin)])
def request_email(payload: EmailRequest, request: Request, db: Database = Depends(get_db)):
    flow = read_pending(request, db)
    if flow["identity"].get("email"):
        raise HTTPException(400, "L'adresse du fournisseur est déjà vérifiée.")
    email_verification.issue(db, str(payload.email), "oauth", flow["_id"])
    return {"message": "Un code de vérification a été envoyé à votre adresse email."}


@router.post("/email/confirm", dependencies=[Depends(same_origin)])
def confirm_email(payload: EmailConfirm, request: Request, db: Database = Depends(get_db)):
    flow = read_pending(request, db)
    if flow["identity"].get("email"):
        raise HTTPException(400, "L'adresse est déjà vérifiée.")
    email = str(payload.email).lower()
    email_verification.consume(db, email, "oauth", flow["_id"], payload.code)
    db.oauth_flows.update_one({"_id": flow["_id"], "identity.email": None}, {"$set": {"identity.email": email}})
    return {"message": "Adresse email vérifiée."}


@router.post("/complete", dependencies=[Depends(same_origin)])
def complete(payload: Complete, request: Request, response: Response, db: Database = Depends(get_db)):
    flow = read_pending(request, db)
    user = get_current_user(request, db) if _extract_token(request) else None
    user = oauth.finish(db, flow, payload.full_name, payload.accept_terms, payload.password, user,
                        request.client.host if request.client else None)
    _set_auth_cookie(response, create_access_token(str(user.id)))
    response.delete_cookie(PENDING_COOKIE, path="/")
    response.headers["Cache-Control"] = "no-store"
    return {"redirect_url": "/admin" if user.is_admin else flow["next"]}
