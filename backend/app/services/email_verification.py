"""Codes email à usage unique, expirables, avec plafond d'envoi et d'essais."""
import hashlib
import hmac
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from app.core.config import settings


def digest(value):
    return hmac.new(settings.JWT_SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def send_code(email, code):
    if not settings.SMTP_HOST or not settings.SMTP_FROM:
        raise HTTPException(503, "L'envoi d'email n'est pas configuré. Contactez l'administrateur.")
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = email
    message["Subject"] = "Votre code de vérification TunWork"
    message.set_content("Votre code TunWork : {0}\nIl expire dans 10 minutes. Ne le partagez pas.".format(code))
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
            if settings.SMTP_STARTTLS:
                smtp.starttls(context=ssl.create_default_context())
            elif settings.is_production:
                raise HTTPException(503, "TLS SMTP doit être activé en production.")
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        raise HTTPException(503, "L'email n'a pas pu être envoyé. Réessayez plus tard.")


def issue(db, email, purpose, browser, deliver=True):
    now = datetime.now(timezone.utc)
    email = email.strip().lower()
    # Un seul envoi par minute/adresse et par navigateur, même en concurrence.
    for scope in (email, browser):
        key = digest("rate:{0}:{1}:{2}".format(purpose, scope, int(now.timestamp()) // 60))
        try:
            db.email_challenges.insert_one({"_id": key, "expires_at": now + timedelta(minutes=2)})
        except DuplicateKeyError:
            raise HTTPException(429, "Patientez une minute avant de demander un nouveau code.")
    code = "{0:06d}".format(secrets.randbelow(1000000))
    key = digest("{0}:{1}:{2}".format(purpose, email, browser))
    db.email_challenges.replace_one({"_id": key}, {
        "_id": key, "email": email, "purpose": purpose, "created_at": now,
        "expires_at": now + timedelta(minutes=10), "attempts": 0,
        "code_hash": digest(key + code),
    }, upsert=True)
    if deliver:
        try:
            send_code(email, code)
        except HTTPException:
            db.email_challenges.delete_one({"_id": key})
            raise


def consume(db, email, purpose, browser, code):
    key = digest("{0}:{1}:{2}".format(purpose, email.strip().lower(), browser))
    doc = db.email_challenges.find_one_and_update(
        {"_id": key, "expires_at": {"$gt": datetime.now(timezone.utc)}, "attempts": {"$lt": 5}},
        {"$inc": {"attempts": 1}}, return_document=ReturnDocument.AFTER)
    if not doc or not hmac.compare_digest(doc["code_hash"], digest(key + code)):
        raise HTTPException(400, "Code invalide ou expiré. Demandez un nouveau code.")
    if not db.email_challenges.delete_one({"_id": key, "code_hash": doc["code_hash"]}).deleted_count:
        raise HTTPException(400, "Ce code a déjà été utilisé.")
