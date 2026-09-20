"""Idempotent additive billing migration; never updates existing catalog prices."""

from uuid import UUID, uuid5

from app.schemas.billing import PlanInput
from app.services.subscription_service import utcnow

NAMESPACE = UUID("e0c190c4-ab74-429b-82cb-176fe6a24a8e")


def ensure_billing_indexes(db):
    db.billing_plans.create_index("slug", unique=True)
    db.billing_plans.create_index([("active", 1), ("display_order", 1)])
    db.billing_promotions.create_index("code", unique=True)
    db.billing_payments.create_index([("user_id", 1), ("idempotency_key", 1)], unique=True)
    db.billing_payments.create_index("provider_payment_id", unique=True, sparse=True)
    db.billing_payments.create_index("user_id", unique=True, partialFilterExpression={"open": True}, name="one_open_payment_per_user")
    db.billing_payments.create_index([("user_id", 1), ("paid_at", -1)])
    db.billing_payments.create_index([("user_id", 1), ("created_at", -1)])
    db.billing_payments.create_index([("open", 1), ("verify_after", 1)])
    db.billing_payments.create_index("promo_id")
    db.billing_payments.create_index("plan_id")
    db.billing_rate_limits.create_index("expires_at", expireAfterSeconds=0)
    db.billing_audit.create_index([("item_id", 1), ("at", -1)])


def migrate(db):
    ensure_billing_indexes(db)
    # Paid packs are drafts: no invented commercial prices/features go live.
    for order, name in enumerate(("Free", "Pro", "Business", "Business Plus")):
        slug = name.lower().replace(" ", "-")
        plan = PlanInput(name=name, slug=slug, price_millimes=0 if order == 0 else 1000,
                         active=order == 0, display_order=order,
                         description="Accès gratuit aux fonctionnalités actuelles." if order == 0 else "Brouillon : définir le tarif et les fonctionnalités avant activation.")
        db.billing_plans.update_one({"slug": slug}, {"$setOnInsert": {
            "_id": str(uuid5(NAMESPACE, slug)), **plan.model_dump(), "created_at": utcnow(), "updated_at": utcnow()}}, upsert=True)
