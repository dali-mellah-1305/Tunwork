"""Subscriptions are embedded in PAID payments for atomic activation on standalone MongoDB."""

from datetime import datetime, timedelta, timezone


def utcnow():
    return datetime.now(timezone.utc)


def utc_document(value):
    """PyMongo returns naive UTC datetimes by default; API dates must carry UTC."""
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if isinstance(value, dict):
        return {key: utc_document(item) for key, item in value.items()}
    if isinstance(value, list):
        return [utc_document(item) for item in value]
    return value


def subscription_for(payment, now):
    return {"plan_id": payment["plan_id"], "name": payment["plan"]["name"],
            "slug": payment["plan"]["slug"], "features": payment["plan"]["features"],
            "starts_at": now, "ends_at": now + timedelta(days=payment["plan"]["duration_days"]),
            "status": "active", "transaction_id": payment["_id"]}


def current_subscription(db, user_id):
    # A newly confirmed purchase replaces the previous pack, without stacking days.
    # Always inspect the latest purchase, so cancelled/expired plans never resurrect old ones.
    latest = db.billing_payments.find_one({"user_id": user_id, "status": "PAID"}, sort=[("paid_at", -1), ("_id", -1)])
    if latest:
        subscription = utc_document(latest["subscription"])
        end = subscription["ends_at"].replace(tzinfo=timezone.utc)
        if subscription["status"] == "active" and end <= utcnow():
            subscription["status"] = "expired"
        if subscription["status"] == "active":
            return subscription
        return {"name": "Free", "slug": "free", "status": subscription["status"],
                "ends_at": subscription["ends_at"], "previous_plan": subscription["name"]}
    return {"name": "Free", "slug": "free", "status": "active", "ends_at": None}
