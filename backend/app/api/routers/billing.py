"""Public catalog, authenticated checkout, and untrusted callback notifications."""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.billing_security import billing_csrf, public_rate_limit, rate_limit
from app.api.deps import get_current_user
from app.database import get_db
from app.schemas.billing import CheckoutInput, QuoteInput
from app.services import billing_catalog_service as catalog, payment_service as payments
from app.services.flouci_provider import ProviderError, get_payment_provider
from app.services.subscription_service import current_subscription

router = APIRouter(prefix="/billing", tags=["billing"], dependencies=[Depends(public_rate_limit)])


def provider():
    try:
        return get_payment_provider()
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None


@router.get("/plans")
def plans(db=Depends(get_db)):
    return [catalog.public(p) for p in db.billing_plans.find({"active": True, "archived": {"$ne": True}}).sort([("display_order", 1), ("name", 1)])]


@router.get("/subscription")
def subscription(user=Depends(get_current_user), db=Depends(get_db)):
    return current_subscription(db, user.id)


@router.post("/quote", dependencies=[Depends(billing_csrf)])
def quote(payload: QuoteInput, user=Depends(get_current_user), db=Depends(get_db)):
    rate_limit(db, f"quote:{user.id}", 30)
    pricing = catalog.quote(db, payload.plan_id, payload.promo_code)
    return {k: v for k, v in pricing.items() if k not in {"plan", "promotion"}}


@router.post("/checkout", dependencies=[Depends(billing_csrf)])
def checkout(payload: CheckoutInput, user=Depends(get_current_user), db=Depends(get_db)):
    rate_limit(db, f"checkout:{user.id}", 8)
    return payments.checkout(db, user.id, payload, provider())


@router.get("/transactions")
def transactions(page: int = Query(1, ge=1), user=Depends(get_current_user), db=Depends(get_db)):
    query = {"user_id": user.id}
    return {"items": [payments.payment_view(p) for p in db.billing_payments.find(query).sort("created_at", -1).skip((page - 1) * 20).limit(20)],
            "total": db.billing_payments.count_documents(query), "page": page}


@router.get("/transactions/{reference}")
def transaction(reference: UUID, user=Depends(get_current_user), db=Depends(get_db)):
    return payments.payment_view(payments.find_payment(db, str(reference), user.id))


@router.post("/transactions/{reference}/verify", dependencies=[Depends(billing_csrf)])
def verify(reference: UUID, user=Depends(get_current_user), db=Depends(get_db)):
    rate_limit(db, f"verify:{user.id}", 10)
    payments.find_payment(db, str(reference), user.id)
    try:
        return payments.verify(db, str(reference), provider())
    except ProviderError as exc:
        raise HTTPException(503, str(exc)) from None


@router.api_route("/callback/{reference}/{token}", methods=["GET", "POST"])
def callback(reference: UUID, token: str, db=Depends(get_db)):
    payment = payments.find_payment(db, str(reference))
    if len(token) > 100 or not payments.valid_callback(payment, token):
        raise HTTPException(404, "Notification inconnue.")
    # Payload/signature format is not assumed. The opaque URL is only a spam
    # barrier; the authenticated verify API is the sole payment authority.
    if not payment.get("provider_payment_id"):
        raise HTTPException(503, "Paiement en cours de création.")
    try:
        payments.verify(db, str(reference), provider())
    except ProviderError:
        raise HTTPException(503, "Vérification temporairement indisponible.") from None
    return {"received": True}
