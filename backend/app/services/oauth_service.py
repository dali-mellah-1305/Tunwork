"""OAuth Authorization Code + PKCE. Les tokens fournisseurs ne sont jamais persistés."""
import base64
import hashlib
import secrets
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import HTTPException
from pydantic import EmailStr, TypeAdapter, ValidationError
from pymongo.errors import DuplicateKeyError

from app.core.config import settings
from app.models_mongo.counters import next_id
from app.models_mongo.user import User
from app.services import auth_service, signup_guard
from app.services.email_verification import digest

PROVIDERS = {
    "google": {"authorize": "https://accounts.google.com/o/oauth2/v2/auth",
               "token": "https://oauth2.googleapis.com/token", "scope": "openid email profile"},
    "github": {"authorize": "https://github.com/login/oauth/authorize",
               "token": "https://github.com/login/oauth/access_token", "scope": "read:user user:email"},
}


def config(provider):
    if provider not in PROVIDERS:
        raise HTTPException(404, "Fournisseur inconnu.")
    prefix = provider.upper()
    client_id = getattr(settings, prefix + "_CLIENT_ID")
    secret = getattr(settings, prefix + "_CLIENT_SECRET")
    callback = getattr(settings, prefix + "_CALLBACK_URL")
    app = urlsplit(settings.OAUTH_APP_URL)
    target = urlsplit(callback)
    if (not client_id or not secret or app.scheme not in ("http", "https") or not app.netloc
            or (target.scheme, target.netloc) != (app.scheme, app.netloc)
            or target.path != settings.API_PREFIX + "/auth/oauth/" + provider + "/callback"
            or target.query or target.fragment or app.path not in ("", "/")
            or (settings.is_production and (app.scheme != "https" or not settings.AUTH_COOKIE_SECURE))):
        raise HTTPException(503, "Cette connexion n'est pas configurée. Utilisez votre email ou contactez l'administrateur.")
    return client_id, secret, callback


def allowed_next(value):
    # Les destinations externes et les redirections vers des routes arbitraires sont exclues.
    if value and re.fullmatch(r"/payment/(?:checkout\?plan|return\?transaction)=[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", value):
        return value
    return "/dashboard"


def begin(db, provider, profile_type, browser, device_hash, next_url):
    client_id, _, callback = config(provider)
    if provider == "github" and profile_type != "student":
        raise HTTPException(403, "La connexion avec GitHub est réservée aux profils étudiants.")
    state, verifier, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    db.oauth_flows.insert_one({
        "_id": digest(state), "kind": "authorization", "provider": provider,
        "profile_type": profile_type, "browser": digest(browser), "device_hash": device_hash,
        "verifier": verifier, "nonce": nonce, "next": allowed_next(next_url),
        "expires_at": datetime.now(timezone.utc) + timedelta(minutes=10),
    })
    params = {"client_id": client_id, "redirect_uri": callback, "response_type": "code",
              "scope": PROVIDERS[provider]["scope"], "state": state,
              "code_challenge": base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode(),
              "code_challenge_method": "S256"}
    if provider == "google":
        params.update(nonce=nonce, prompt="select_account")
    return PROVIDERS[provider]["authorize"] + "?" + urlencode(params)


def consume_state(db, provider, state, browser):
    flow = db.oauth_flows.find_one_and_delete({
        "_id": digest(state), "kind": "authorization", "provider": provider,
        "browser": digest(browser), "expires_at": {"$gt": datetime.now(timezone.utc)},
    })
    if not flow:
        raise HTTPException(400, "La demande de connexion est invalide ou expirée. Réessayez.")
    return flow


def checked_email(value):
    try:
        return str(TypeAdapter(EmailStr).validate_python(value)).lower()
    except (ValidationError, TypeError):
        return None


def safe_url(value):
    return value if isinstance(value, str) and value.startswith("https://") else None


def exchange(provider, code, flow):
    client_id, secret, callback = config(provider)
    try:
        with httpx.Client(timeout=15, follow_redirects=False) as client:
            response = client.post(PROVIDERS[provider]["token"], data={
                "client_id": client_id, "client_secret": secret, "redirect_uri": callback,
                "grant_type": "authorization_code", "code": code, "code_verifier": flow["verifier"],
            }, headers={"Accept": "application/json"})
            response.raise_for_status()
            token = response.json()
            if provider == "google":
                encoded = token["id_token"]
                header = jwt.get_unverified_header(encoded)
                keys = client.get("https://www.googleapis.com/oauth2/v3/certs")
                keys.raise_for_status()
                key = next(k for k in keys.json()["keys"] if k["kid"] == header.get("kid"))
                claims = jwt.decode(encoded, jwt.PyJWK.from_dict(key).key, algorithms=["RS256"],
                                    audience=client_id, issuer=["https://accounts.google.com", "accounts.google.com"],
                                    options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"]})
                if (claims["nonce"] != flow["nonce"] or (claims.get("azp") and claims["azp"] != client_id)
                        or (isinstance(claims["aud"], list) and len(claims["aud"]) > 1 and claims.get("azp") != client_id)):
                    raise ValueError("nonce/audience")
                subject = claims["sub"]
                email = checked_email(claims.get("email")) if claims.get("email_verified") is True else None
                data = {"full_name": claims.get("name", ""), "first_name": claims.get("given_name"),
                        "last_name": claims.get("family_name"), "avatar_url": safe_url(claims.get("picture"))}
            else:
                headers = {"Authorization": "Bearer " + token["access_token"], "Accept": "application/vnd.github+json",
                           "X-GitHub-Api-Version": "2022-11-28"}
                response = client.get("https://api.github.com/user", headers=headers)
                response.raise_for_status()
                profile = response.json()
                subject = str(profile["id"])
                response = client.get("https://api.github.com/user/emails", headers=headers)
                # Permission refusée : compléter et vérifier l'adresse dans TunWork.
                emails = [] if response.status_code == 403 else response.raise_for_status().json()
                emails = sorted((e for e in emails if e.get("verified") is True), key=lambda e: not e.get("primary"))
                email = next((checked_email(e.get("email")) for e in emails if checked_email(e.get("email"))), None)
                data = {"full_name": profile.get("name") or "", "username": profile.get("login"),
                        "avatar_url": safe_url(profile.get("avatar_url")), "profile_url": safe_url(profile.get("html_url"))}
            if not isinstance(subject, str) or not subject or subject == "None":
                raise ValueError("subject")
            for field in ("full_name", "first_name", "last_name", "username"):
                if field in data:
                    data[field] = data[field][:120] if isinstance(data[field], str) else ""
            return dict(data, provider=provider, provider_account_id=subject,
                        identity=provider + ":" + subject, email=email)
    except (httpx.HTTPError, jwt.PyJWTError, ValueError, KeyError, TypeError, StopIteration):
        raise HTTPException(502, "La connexion au fournisseur a échoué. Veuillez réessayer.")


def check_user(user, provider):
    if not user.is_active:
        raise HTTPException(403, "Ce compte a été désactivé.")
    if provider == "github" and (user.profile_type != "student" or user.is_admin):
        raise HTTPException(403, "La connexion avec GitHub est réservée aux profils étudiants.")


def linked_user(db, identity):
    doc = db.users.find_one({"oauth_accounts.identity": identity["identity"]})
    if doc:
        user = User.from_document(doc)
        check_user(user, identity["provider"])
        return user
    return None


def pending(db, raw, browser):
    flow = db.oauth_flows.find_one({"_id": digest(raw), "kind": "pending", "browser": digest(browser),
                                  "expires_at": {"$gt": datetime.now(timezone.utc)}})
    if not flow:
        raise HTTPException(400, "Votre demande a expiré. Recommencez la connexion.")
    return flow


def finish(db, flow, full_name, accept_terms, password, current_user, ip):
    identity = flow["identity"]
    email = identity.get("email")
    if not email:
        raise HTTPException(400, "Vérifiez votre adresse email pour continuer.")
    existing = auth_service.get_user_by_email(db, email)
    if existing:
        check_user(existing, identity["provider"])
        if not current_user or current_user.id != existing.id:
            try:
                auth_service.authenticate_user(db, email, password or "")
            except auth_service.AuthError:
                db.oauth_flows.update_one({"_id": flow["_id"]}, {"$inc": {"link_attempts": 1}})
                if flow.get("link_attempts", 0) >= 4:
                    db.oauth_flows.delete_one({"_id": flow["_id"]})
                raise HTTPException(403, "Confirmez avec votre mot de passe TunWork, ou connectez-vous au compte existant avant de réessayer.")
    elif not accept_terms or len(full_name.strip()) < 2:
        raise HTTPException(422, "Complétez votre nom et acceptez les conditions d'utilisation.")
    if identity["provider"] == "github" and flow["profile_type"] != "student":
        raise HTTPException(403, "GitHub est réservé aux étudiants.")
    now = datetime.now(timezone.utc)
    account = {k: identity[k] for k in ("identity", "provider", "provider_account_id", "username", "profile_url") if k in identity}
    account.update(created_at=now, updated_at=now)
    reservation = None
    if not existing:
        try:
            reservation = signup_guard.reserve(db, flow["device_hash"], ip)
        except signup_guard.SignupLimitReachedError:
            raise HTTPException(429, "Trop de comptes ont été créés depuis cet appareil. Réessayez plus tard.")
    if not db.oauth_flows.delete_one({"_id": flow["_id"], "kind": "pending"}).deleted_count:
        if reservation:
            signup_guard.release(db, reservation)
        raise HTTPException(409, "Cette demande a déjà été utilisée.")
    try:
        if existing:
            # Une identité ne peut jamais passer d'un utilisateur à un autre.
            db.users.update_one({"_id": existing.id, "oauth_accounts.identity": {"$ne": identity["identity"]}},
                                {"$push": {"oauth_accounts": account}, "$set": {"updated_at": now}})
            return existing
        doc = {"_id": next_id(db, "users"), "email": email, "full_name": full_name.strip(),
               "password_hash": "", "role": "USER", "profile_type": flow["profile_type"],
               "is_active": True, "created_at": now, "updated_at": now, "terms_accepted_at": now,
               "first_name": identity.get("first_name"), "last_name": identity.get("last_name"),
               "avatar_url": identity.get("avatar_url"), "oauth_accounts": [account]}
        db.users.insert_one(doc)
        return User.from_document(doc)
    except DuplicateKeyError:
        if reservation:
            signup_guard.release(db, reservation)
        raise HTTPException(409, "Ce compte existe déjà. Recommencez la connexion pour le rattacher.")
    except Exception:
        if reservation:
            signup_guard.release(db, reservation)
        raise
