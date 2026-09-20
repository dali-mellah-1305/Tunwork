"""Durable payment state machine; all activation writes are single-document CAS.

No network call is retried on creation. Unknown outcomes remain open for recovery.
Promo slots remain reserved until a provider-confirmed terminal failure.
"""

import hashlib
import hmac
import secrets
from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from app.services import billing_catalog_service as catalog
from app.services.flouci_provider import ProviderError
from app.services.subscription_service import subscription_for, utcnow, utc_document


def payment_view(payment):
    keys = ("user_id", "plan_id", "plan", "amount_millimes", "discount_millimes", "final_millimes", "currency",
            "status", "checkout_url", "created_at", "paid_at", "subscription", "last_verified_at")
    return utc_document({"id": payment["_id"], **{k: payment[k] for k in keys if k in payment}})


def find_payment(db, reference, user_id=None):
    query = {"_id": reference}
    if user_id is not None:
        query["user_id"] = user_id
    result = db.billing_payments.find_one(query)
    if not result:
        raise HTTPException(404, "Transaction introuvable.")
    return result


def release_promo(db, payment):
    if payment.get("promo_id"):
        db.billing_promotions.update_one({"_id": payment["promo_id"]}, {"$pull": {"reservations": payment["_id"]}})


def checkout(db, user_id, payload, provider):
    key = str(payload.idempotency_key)
    existing = db.billing_payments.find_one({"user_id": user_id, "idempotency_key": key})
    if existing:
        if existing["plan_id"] != str(payload.plan_id) or existing.get("promo_code", "") != payload.promo_code.strip().upper():
            raise HTTPException(409, "Cette référence d'achat correspond à une autre demande.")
        return payment_view(existing)
    pricing = catalog.quote(db, payload.plan_id, payload.promo_code)
    now, reference, token = utcnow(), str(uuid4()), secrets.token_urlsafe(32)
    promotion = pricing.pop("promotion")
    plan = pricing.pop("plan")
    payment = {"_id": reference, "user_id": user_id, "plan_id": str(payload.plan_id),
               "plan": {k: plan[k] for k in ("name", "slug", "features", "duration_days")}, **pricing,
               "idempotency_key": key, "promo_id": promotion["_id"] if promotion else None,
               "promo_code": payload.promo_code.strip().upper(), "status": "CREATING", "open": True,
               "created_at": now, "updated_at": now, "provider": "flouci",
               "events": [{"type": "created", "at": now}],
               "callback_hash": hashlib.sha256(token.encode()).hexdigest()}
    try:
        db.billing_payments.insert_one(payment)
    except DuplicateKeyError:
        existing = db.billing_payments.find_one({"user_id": user_id, "idempotency_key": key})
        if existing:
            if existing["plan_id"] != str(payload.plan_id) or existing.get("promo_code", "") != payload.promo_code.strip().upper():
                raise HTTPException(409, "Cette référence d'achat correspond à une autre demande.") from None
            return payment_view(existing)
        raise HTTPException(409, "Un paiement est déjà en cours. Consultez votre historique avant un nouvel achat.") from None
    if promotion and promotion.get("max_uses") is not None:
        reserved = db.billing_promotions.update_one(
            {"_id": promotion["_id"], "active": True, "updated_at": promotion["updated_at"],
             "$expr": {"$lt": [{"$size": {"$ifNull": ["$reservations", []]}}, promotion["max_uses"]]}},
            {"$addToSet": {"reservations": reference}})
        if not reserved.modified_count:
            db.billing_payments.update_one({"_id": reference}, {"$set": {"status": "FAILED", "open": False, "failure_reason": "promotion_unavailable"}})
            raise HTTPException(409, "Le code a changé ou sa limite est atteinte. Recalculez le prix.")
    try:
        generated = provider.create(reference, payment["final_millimes"], token)
        db.billing_payments.update_one({"_id": reference, "status": "CREATING"}, {"$set": {
            "provider_payment_id": generated.payment_id, "checkout_url": generated.url, "status": "PENDING", "updated_at": utcnow()}})
    except (ProviderError, DuplicateKeyError):
        # Could have succeeded remotely: do not release the slot or allow another charge.
        db.billing_payments.update_one({"_id": reference, "status": "CREATING"}, {"$set": {"status": "REVIEW", "updated_at": utcnow()}})
    return payment_view(find_payment(db, reference))


def verify(db, reference, provider):
    payment = find_payment(db, reference)
    if payment["status"] in {"PAID", "FAILED", "CANCELLED", "REFUNDED"}:
        if payment["status"] in {"FAILED", "CANCELLED"}:
            release_promo(db, payment)
        return payment_view(payment)
    if not payment.get("provider_payment_id"):
        return payment_view(payment)
    now = utcnow()
    # Distributed throttle also prevents callback and browser verification races.
    locked = db.billing_payments.find_one_and_update(
        {"_id": reference, "open": True, "$or": [{"verify_after": {"$exists": False}}, {"verify_after": {"$lte": now}}]},
        {"$set": {"verify_after": now + timedelta(seconds=30)}}, return_document=ReturnDocument.AFTER)
    if not locked:
        return payment_view(find_payment(db, reference))
    result = provider.verify(locked["provider_payment_id"])
    return _apply_verified_result(db, locked, result, now)


def _apply_verified_result(db, locked, result, now):
    """Only called with a result obtained from the authenticated provider API."""
    reference = locked["_id"]
    if result.reference != reference or result.amount != locked["final_millimes"]:
        db.billing_payments.update_one({"_id": reference, "open": True}, {"$set": {"status": "REVIEW", "review_reason": "verification_mismatch", "updated_at": now}})
        raise HTTPException(409, "Les informations du paiement nécessitent une vérification par le support.")
    changes = {"last_verified_at": now, "updated_at": now, "provider_status": result.status}
    if result.status == "SUCCESS":
        changes.update(status="PAID", open=False, paid_at=now, subscription=subscription_for(locked, now))
    elif result.status in {"FAILURE", "EXPIRED"}:
        changes.update(status="FAILED" if result.status == "FAILURE" else "CANCELLED", open=False)
    else:
        changes.update(status="PENDING")
    update = {"$set": changes}
    if changes.get("status") != locked["status"]:
        update["$push"] = {"events": {"type": changes["status"].lower(), "at": now}}
    db.billing_payments.update_one({"_id": reference, "open": True}, update)
    saved = find_payment(db, reference)
    if saved["status"] in {"FAILED", "CANCELLED"}:
        release_promo(db, saved)
    return payment_view(saved)


def valid_callback(payment, token):
    return hmac.compare_digest(payment["callback_hash"], hashlib.sha256(token.encode()).hexdigest())


def recover(db, reference, payment_id, provider, actor_id):
    payment = find_payment(db, reference)
    if payment.get("provider_payment_id") or payment["status"] not in {"CREATING", "REVIEW"}:
        raise HTTPException(409, "Cette transaction ne nécessite pas de rattachement.")
    result = provider.verify(payment_id)
    if result.reference != reference or result.amount != payment["final_millimes"]:
        raise HTTPException(409, "Ce paiement ne correspond pas à la transaction.")
    now = utcnow()
    try:
        attached = db.billing_payments.update_one({"_id": reference, "provider_payment_id": {"$exists": False}, "open": True},
            {"$set": {"provider_payment_id": payment_id, "status": "PENDING", "recovered_by": actor_id,
                      "updated_at": now, "verify_after": now + timedelta(seconds=30)}})
    except DuplicateKeyError:
        raise HTTPException(409, "Ce paiement est déjà rattaché.") from None
    if not attached.modified_count:
        raise HTTPException(409, "Cette transaction a déjà été rattachée.")
    # Reuse the result; do not immediately ping Flouci a second time.
    return _apply_verified_result(db, find_payment(db, reference), result, now)
