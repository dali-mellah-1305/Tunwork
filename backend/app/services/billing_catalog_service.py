"""Catalog persistence and server-side pricing."""

from uuid import uuid4
from datetime import timezone

from fastapi import HTTPException
from pymongo.errors import DuplicateKeyError

from app.services.subscription_service import utcnow, utc_document


def public(document):
    return utc_document({"id": document["_id"], **{k: v for k, v in document.items() if k not in {"_id", "reservations", "updated_by"}}})


def save(db, collection, payload, item_id=None, actor_id=None):
    values = payload.model_dump(mode="python")
    if "plan_ids" in values:
        values["plan_ids"] = [str(x) for x in values["plan_ids"]]
        if db.billing_plans.count_documents({"_id": {"$in": values["plan_ids"]}}) != len(set(values["plan_ids"])):
            raise HTTPException(422, "Un pack sélectionné n'existe pas.")
    target = db[collection]
    now = utcnow()
    if item_id:
        previous = target.find_one({"_id": item_id})
        if not previous:
            raise HTTPException(404, "Élément introuvable.")
        if collection == "billing_plans" and (previous["slug"] == "free") != (values["slug"] == "free"):
            raise HTTPException(422, "Le type gratuit/payant d'un pack est immuable.")
        if collection == "billing_plans" and previous.get("archived"):
            raise HTTPException(409, "Ce pack est archivé. Créez un nouveau pack.")
        # Limited/unlimited mode cannot change after reservations: otherwise older
        # unlimited purchases would escape a newly introduced limit.
        if collection == "billing_promotions":
            if values["max_uses"] != previous.get("max_uses") or values["code"] != previous["code"]:
                raise HTTPException(409, "Le code et la limite sont immuables après création. Créez un nouveau code.")
    else:
        item_id = str(uuid4())
    try:
        target.update_one({"_id": item_id}, {"$set": {**values, "updated_at": now, "updated_by": actor_id},
                          "$setOnInsert": {"created_at": now}}, upsert=True)
    except DuplicateKeyError:
        raise HTTPException(409, "Ce slug ou code existe déjà.") from None
    db.billing_audit.insert_one({"_id": str(uuid4()), "actor_id": actor_id, "action": "catalog_saved",
                                "collection": collection, "item_id": item_id, "at": now, "values": values})
    return public(target.find_one({"_id": item_id}))


def archive_plan(db, item_id, actor_id):
    plan = db.billing_plans.find_one({"_id": item_id})
    if not plan:
        raise HTTPException(404, "Pack introuvable.")
    if plan["slug"] == "free":
        raise HTTPException(422, "Le plan Free ne peut pas être archivé.")
    # Always archive: safe even when checkout races with the admin operation.
    db.billing_plans.update_one({"_id": item_id}, {"$set": {"active": False, "archived": True, "updated_at": utcnow(), "updated_by": actor_id}})
    db.billing_audit.insert_one({"_id": str(uuid4()), "actor_id": actor_id, "action": "plan_archived", "item_id": item_id, "at": utcnow()})
    return {"message": "Pack archivé. Historique conservé."}


def quote(db, plan_id, promo_code=""):
    plan = db.billing_plans.find_one({"_id": str(plan_id), "active": True, "archived": {"$ne": True}})
    if not plan:
        raise HTTPException(404, "Pack indisponible ou désactivé.")
    if plan["price_millimes"] <= 0:
        raise HTTPException(422, "Le plan Free ne nécessite pas de paiement.")
    base = plan["price_millimes"]
    pack_discount = base * plan.get("discount_percent", 0) // 100
    remaining = base - pack_discount
    promotion = None
    promo_discount = 0
    if promo_code.strip():
        promotion = db.billing_promotions.find_one({"code": promo_code.strip().upper(), "active": True})
        now = utcnow()
        if not promotion:
            raise HTTPException(422, "Code promotionnel invalide.")
        start, end = promotion.get("starts_at"), promotion.get("expires_at")
        if start and start.replace(tzinfo=timezone.utc) > now:
            raise HTTPException(422, "Ce code n'est pas encore utilisable.")
        if end and end.replace(tzinfo=timezone.utc) <= now:
            raise HTTPException(422, "Ce code a expiré.")
        if promotion.get("plan_ids") and str(plan_id) not in promotion["plan_ids"]:
            raise HTTPException(422, "Ce code ne s'applique pas à ce pack.")
        if promotion.get("max_uses") is not None and len(promotion.get("reservations", [])) >= promotion["max_uses"]:
            raise HTTPException(422, "La limite d'utilisation du code est atteinte.")
        promo_discount = remaining * promotion["value"] // 100 if promotion["kind"] == "percent" else promotion["value"]
    final = remaining - promo_discount
    if final <= 0:
        raise HTTPException(422, "La remise doit laisser un montant payable positif.")
    return {"plan": plan, "promotion": promotion, "amount_millimes": base,
            "discount_millimes": pack_discount + promo_discount, "final_millimes": final, "currency": "TND"}
