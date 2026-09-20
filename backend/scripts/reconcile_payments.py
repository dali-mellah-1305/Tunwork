"""Run every minute via scheduler: python -m scripts.reconcile_payments.

Recovers missed callbacks without browser activity. Sequential, bounded batches.
Unknown creation outcomes need an administrator to attach the verified Flouci ID.
"""

from datetime import timedelta

from fastapi import HTTPException

from app.database.mongo import get_database, close
from app.services.flouci_provider import get_payment_provider, ProviderError
from app.services.payment_service import verify, release_promo
from app.services.subscription_service import utcnow


def reconcile(db, provider):
    now = utcnow()
    db.billing_payments.update_many({"status": "CREATING", "created_at": {"$lt": now - timedelta(minutes=2)}},
                                   {"$set": {"status": "REVIEW", "updated_at": now}})
    processed = 0
    for payment in db.billing_payments.find({"open": True, "provider_payment_id": {"$exists": True},
            "$or": [{"verify_after": {"$exists": False}}, {"verify_after": {"$lte": now}}]}).sort("updated_at", 1).limit(50):
        try:
            verify(db, payment["_id"], provider)
            processed += 1
        except (ProviderError, HTTPException):
            # Backoff stops a bad/old record monopolizing each batch.
            db.billing_payments.update_one({"_id": payment["_id"], "open": True},
                {"$set": {"verify_after": now + timedelta(minutes=10), "updated_at": now}})
    # Repair interrupted slot releases. Idempotent and never releases unknown payments.
    for promo in db.billing_promotions.find({"reservations.0": {"$exists": True}}):
        for payment in db.billing_payments.find({"_id": {"$in": promo["reservations"]}, "status": {"$in": ["FAILED", "CANCELLED"]}}):
            release_promo(db, payment)
    return processed


if __name__ == "__main__":
    try:
        count = reconcile(get_database(), get_payment_provider())
        print(f"Verified {count} payments.")
    finally:
        close()
