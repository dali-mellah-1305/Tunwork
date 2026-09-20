"""Optional concurrency smoke test using an isolated LOCAL MongoDB database.

Run from backend: python -m tests.billing_mongo_smoke
Uses only FakeProvider, never Flouci. Creates then drops its own UUID-named DB.
"""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import HTTPException
from pymongo import MongoClient

from app.core.config import settings
from app.database.billing_migration import ensure_billing_indexes
from app.schemas.billing import PlanInput, PromotionInput
from app.services import billing_catalog_service as catalog, payment_service as payments
from app.services.subscription_service import current_subscription
from tests.test_billing import FakeProvider, payload


def run():
    if urlparse(settings.MONGODB_URI).hostname not in {"localhost", "127.0.0.1"}:
        raise RuntimeError("This test only allows a local MongoDB instance.")
    name = "tunwork_billing_smoke_" + uuid4().hex
    client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=5000)
    db = client[name]
    try:
        ensure_billing_indexes(db)
        plan = catalog.save(db, "billing_plans", PlanInput(name="Pro", slug="pro", price_millimes=30000, active=True))
        catalog.save(db, "billing_promotions", PromotionInput(code="LIMIT3", value=20, max_uses=3))
        provider = FakeProvider()

        def buy(user_id):
            try:
                return payments.checkout(db, user_id, payload(plan, "LIMIT3"), provider)["status"]
            except HTTPException:
                return "rejected"

        with ThreadPoolExecutor(max_workers=16) as pool:
            statuses = list(pool.map(buy, range(1, 17)))
        assert statuses.count("PENDING") == 3, statuses
        assert len(provider.created) == 3
        confirmed = list(db.billing_payments.find({"status": "PENDING"}))
        for payment in confirmed:
            provider.confirm(payment)
        with ThreadPoolExecutor(max_workers=16) as pool:
            list(pool.map(lambda payment: payments.verify(db, payment["_id"], provider), confirmed * 8))
        assert provider.verifications == 3
        assert db.billing_payments.count_documents({"status": "PAID", "subscription": {"$exists": True}}) == 3
        for payment in confirmed:
            assert current_subscription(db, payment["user_id"])["name"] == "Pro"
        assert len(db.billing_promotions.find_one({"code": "LIMIT3"})["reservations"]) == 3

        key = uuid4()
        with ThreadPoolExecutor(max_workers=16) as pool:
            same_order = list(pool.map(lambda _: payments.checkout(db, 99, payload(plan, key=key), provider), range(16)))
        assert len({p["id"] for p in same_order}) == 1
        assert len(provider.created) == 4
        print("Real MongoDB concurrency passed: limited promo, idempotent checkout and atomic activation.")
    finally:
        # Only the unique database created above is ever removed.
        assert name.startswith("tunwork_billing_smoke_") and len(name) == len("tunwork_billing_smoke_") + 32
        client.drop_database(name)
        client.close()


if __name__ == "__main__":
    run()
