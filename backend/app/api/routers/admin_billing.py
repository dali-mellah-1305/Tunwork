"""Billing administration; no endpoint can manually grant PAID or premium."""

import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.billing_security import billing_csrf, rate_limit
from app.api.deps import get_current_admin
from app.api.routers.billing import provider
from app.database import get_db
from app.schemas.billing import PlanInput, PromotionInput, RecoveryInput
from app.services import billing_catalog_service as catalog, payment_service as payments
from app.services.flouci_provider import ProviderError

router = APIRouter(prefix="/admin/billing", tags=["admin billing"],
                   dependencies=[Depends(get_current_admin), Depends(billing_csrf)])


@router.get("/plans")
def plans(db=Depends(get_db)):
    return [catalog.public(p) for p in db.billing_plans.find().sort("display_order", 1)]


@router.post("/plans")
def create_plan(payload: PlanInput, admin=Depends(get_current_admin), db=Depends(get_db)):
    rate_limit(db, f"admin-write:{admin.id}", 60)
    return catalog.save(db, "billing_plans", payload, actor_id=admin.id)


@router.put("/plans/{item_id}")
def update_plan(item_id: UUID, payload: PlanInput, admin=Depends(get_current_admin), db=Depends(get_db)):
    return catalog.save(db, "billing_plans", payload, str(item_id), admin.id)


@router.delete("/plans/{item_id}")
def archive_plan(item_id: UUID, admin=Depends(get_current_admin), db=Depends(get_db)):
    return catalog.archive_plan(db, str(item_id), admin.id)


@router.get("/promotions")
def promotions(page: int = Query(1, ge=1), db=Depends(get_db)):
    items = []
    for p in db.billing_promotions.find().sort("created_at", -1).skip((page - 1) * 50).limit(50):
        items.append({**catalog.public(p), "reserved_uses": len(p.get("reservations", [])),
                      "paid_uses": db.billing_payments.count_documents({"promo_id": p["_id"], "status": "PAID"})})
    return {"items": items, "total": db.billing_promotions.count_documents({}), "page": page}


@router.post("/promotions/generate-code")
def generate_code(admin=Depends(get_current_admin), db=Depends(get_db)):
    rate_limit(db, f"admin-write:{admin.id}", 60)
    return {"code": "TW-" + secrets.token_hex(6).upper()}


@router.post("/promotions")
def create_promotion(payload: PromotionInput, admin=Depends(get_current_admin), db=Depends(get_db)):
    return catalog.save(db, "billing_promotions", payload, actor_id=admin.id)


@router.put("/promotions/{item_id}")
def update_promotion(item_id: UUID, payload: PromotionInput, admin=Depends(get_current_admin), db=Depends(get_db)):
    return catalog.save(db, "billing_promotions", payload, str(item_id), admin.id)


@router.get("/transactions")
def transactions(page: int = Query(1, ge=1), db=Depends(get_db)):
    return {"items": [{**payments.payment_view(p), "provider_payment_id": p.get("provider_payment_id"),
                       "review_reason": p.get("review_reason")} for p in db.billing_payments.find().sort("created_at", -1).skip((page - 1) * 20).limit(20)],
            "total": db.billing_payments.count_documents({}), "page": page}


@router.post("/transactions/{reference}/recover")
def recover(reference: UUID, payload: RecoveryInput, admin=Depends(get_current_admin), db=Depends(get_db)):
    rate_limit(db, f"admin-recover:{admin.id}", 10)
    try:
        return payments.recover(db, str(reference), payload.payment_id, provider(), admin.id)
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None
