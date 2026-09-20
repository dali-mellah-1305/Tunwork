"""Payment API and state-machine tests. Never contacts Flouci."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.database.billing_migration import migrate
from app.schemas.billing import CheckoutInput, PlanInput, PromotionInput
from app.services import billing_catalog_service as catalog, payment_service as payments
from app.services.flouci_provider import GeneratedPayment, VerifiedPayment, ProviderError
from app.services.subscription_service import current_subscription, utcnow
from scripts.reconcile_payments import reconcile

HEADERS = {"X-Billing-Request": "1", "Origin": "http://localhost:3000"}


class FakeProvider:
    def __init__(self):
        self.created = []
        self.states = {}
        self.verifications = 0
        self.fail_creation = False

    def create(self, reference, amount, token):
        self.created.append((reference, amount, token))
        if self.fail_creation:
            raise ProviderError("Service indisponible.")
        identifier = str(uuid4())
        self.states[identifier] = VerifiedPayment("PENDING", amount, reference)
        return GeneratedPayment(identifier, "https://flouci.com/pay/" + identifier)

    def verify(self, payment_id):
        self.verifications += 1
        return self.states[payment_id]

    def confirm(self, payment, status="SUCCESS", amount=None, reference=None):
        pid = payment["provider_payment_id"]
        self.states[pid] = VerifiedPayment(status, amount if amount is not None else payment["final_millimes"], reference or payment["_id"])


@pytest.fixture
def provider(monkeypatch):
    instance = FakeProvider()
    monkeypatch.setattr("app.api.routers.billing.get_payment_provider", lambda: instance)
    return instance


@pytest.fixture
def plan(db_session):
    return catalog.save(db_session, "billing_plans", PlanInput(
        name="Pro", slug="pro", price_millimes=30000, duration_days=30,
        active=True, features=["Fonctionnalité"], discount_percent=10))


def payload(plan, code="", key=None):
    return CheckoutInput(plan_id=plan["id"], promo_code=code, idempotency_key=key or uuid4())


def promotion(db, **kwargs):
    data = {"code": "WELCOME20", "kind": "percent", "value": 20, **kwargs}
    return catalog.save(db, "billing_promotions", PromotionInput(**data))


def purchase(db, plan, provider, user=1, code="", key=None):
    result = payments.checkout(db, user, payload(plan, code, key), provider)
    return db.billing_payments.find_one({"_id": result["id"]})


def login(client, valid_payload):
    assert client.post("/api/auth/register", json=valid_payload).status_code == 201
    assert client.post("/api/auth/login", json={"email": valid_payload["email"], "password": valid_payload["password"]}).status_code == 200


def test_catalog_migration_is_additive_and_idempotent(db_session):
    migrate(db_session)
    pro = db_session.billing_plans.find_one({"slug": "pro"})
    db_session.billing_plans.update_one({"_id": pro["_id"]}, {"$set": {"price_millimes": 45000}})
    migrate(db_session)
    assert db_session.billing_plans.count_documents({}) == 4
    assert db_session.billing_plans.find_one({"slug": "pro"})["price_millimes"] == 45000
    assert db_session.billing_plans.count_documents({"active": True}) == 1


def test_server_price_and_valid_promotion(db_session, plan, provider):
    promotion(db_session)
    payment = purchase(db_session, plan, provider, code=" welcome20 ")
    assert payment["amount_millimes"] == 30000
    assert payment["discount_millimes"] == 8400
    assert payment["final_millimes"] == 21600
    assert provider.created[0][1] == 21600
    assert payment["status"] == "PENDING"
    assert current_subscription(db_session, 1)["name"] == "Free"


@pytest.mark.parametrize("changes,message", [
    ({"expires_at": utcnow() - timedelta(days=1)}, "expiré"),
    ({"starts_at": utcnow() + timedelta(days=1)}, "encore"),
    ({"active": False}, "invalide"),
    ({"plan_ids": [uuid4()]}, "pack"),
])
def test_invalid_promotions(db_session, plan, changes, message):
    # Bypass catalog's referenced-plan check to represent an old archived scope.
    record = PromotionInput(code="WELCOME20", value=20, **changes).model_dump()
    record["plan_ids"] = [str(x) for x in record["plan_ids"]]
    db_session.billing_promotions.insert_one({"_id": str(uuid4()), "updated_at": utcnow(), **record})
    with pytest.raises(HTTPException) as exc:
        catalog.quote(db_session, plan["id"], "WELCOME20")
    assert message in exc.value.detail


def test_unknown_code_and_nonpositive_amount_rejected(db_session, plan):
    with pytest.raises(HTTPException):
        catalog.quote(db_session, plan["id"], "NOTREAL")
    promotion(db_session, kind="fixed", value=50000)
    with pytest.raises(HTTPException):
        catalog.quote(db_session, plan["id"], "WELCOME20")


def test_paid_activation_is_atomic_and_idempotent(db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    provider.confirm(payment)
    first = payments.verify(db_session, payment["_id"], provider)
    second = payments.verify(db_session, payment["_id"], provider)
    assert first == second
    assert provider.verifications == 1
    assert db_session.billing_payments.count_documents({"subscription": {"$exists": True}}) == 1
    assert current_subscription(db_session, 1)["name"] == "Pro"
    assert first["subscription"]["ends_at"] - first["subscription"]["starts_at"] == timedelta(days=30)


@pytest.mark.parametrize("state,expected", [("FAILURE", "FAILED"), ("EXPIRED", "CANCELLED"), ("PENDING", "PENDING")])
def test_provider_states(db_session, plan, provider, state, expected):
    promo = promotion(db_session, max_uses=1)
    payment = purchase(db_session, plan, provider, code=promo["code"])
    provider.confirm(payment, state)
    result = payments.verify(db_session, payment["_id"], provider)
    assert result["status"] == expected
    assert current_subscription(db_session, 1)["name"] == "Free"
    claims = db_session.billing_promotions.find_one({"_id": promo["id"]})["reservations"]
    assert len(claims) == (1 if state == "PENDING" else 0)


@pytest.mark.parametrize("tamper", [{"amount": 1}, {"reference": "other-order"}])
def test_verification_mismatch_never_activates(db_session, plan, provider, tamper):
    payment = purchase(db_session, plan, provider)
    provider.confirm(payment, **tamper)
    with pytest.raises(HTTPException):
        payments.verify(db_session, payment["_id"], provider)
    assert current_subscription(db_session, 1)["name"] == "Free"
    assert payments.find_payment(db_session, payment["_id"])["status"] == "REVIEW"


def test_creation_timeout_blocks_second_charge_and_reserves_coupon(db_session, plan, provider):
    promo = promotion(db_session, max_uses=1)
    provider.fail_creation = True
    payment = purchase(db_session, plan, provider, code=promo["code"])
    assert payment["status"] == "REVIEW"
    assert len(db_session.billing_promotions.find_one({"_id": promo["id"]})["reservations"]) == 1
    with pytest.raises(HTTPException):
        purchase(db_session, plan, provider)
    assert len(provider.created) == 1


def test_same_key_is_replayed_but_cannot_change_payload(db_session, plan, provider):
    key = uuid4()
    first = purchase(db_session, plan, provider, key=key)
    replay = purchase(db_session, plan, provider, key=key)
    assert first["_id"] == replay["_id"]
    assert len(provider.created) == 1
    with pytest.raises(HTTPException):
        purchase(db_session, plan, provider, key=key, code="CHANGED")


def test_concurrent_checkout_one_provider_creation(db_session, plan, provider):
    key = uuid4()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: purchase(db_session, plan, provider, key=key), range(4)))
    assert len({p["_id"] for p in results}) == 1
    assert len(provider.created) == 1


def test_concurrent_promotion_cannot_exceed_limit(db_session, plan, provider):
    promotion(db_session, max_uses=1)
    def attempt(user_id):
        try:
            return purchase(db_session, plan, provider, user=user_id, code="WELCOME20")["status"]
        except HTTPException:
            return "rejected"
    with ThreadPoolExecutor(max_workers=4) as pool:
        statuses = list(pool.map(attempt, range(1, 5)))
    assert statuses.count("PENDING") == 1
    assert len(provider.created) == 1


def test_concurrent_confirmations_do_not_extend_subscription(db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    provider.confirm(payment)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda _: payments.verify(db_session, payment["_id"], provider), range(4)))
    saved = payments.find_payment(db_session, payment["_id"])
    assert saved["status"] == "PAID"
    assert saved["subscription"]["ends_at"] - saved["subscription"]["starts_at"] == timedelta(days=30)
    assert provider.verifications == 1


def test_snapshot_survives_pack_edit_and_archive(db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    db_session.billing_plans.update_one({"_id": plan["id"]}, {"$set": {"price_millimes": 99999, "name": "Changed", "duration_days": 500}})
    catalog.archive_plan(db_session, plan["id"], 99)
    provider.confirm(payment)
    saved = payments.verify(db_session, payment["_id"], provider)
    assert saved["subscription"]["name"] == "Pro"
    assert saved["subscription"]["ends_at"] - saved["subscription"]["starts_at"] == timedelta(days=30)
    with pytest.raises(HTTPException):
        purchase(db_session, plan, provider, user=2)


def test_expiration_falls_back_to_free(db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    provider.confirm(payment)
    payments.verify(db_session, payment["_id"], provider)
    db_session.billing_payments.update_one({"_id": payment["_id"]}, {"$set": {"subscription.ends_at": utcnow() - timedelta(seconds=1)}})
    state = current_subscription(db_session, 1)
    assert state["name"] == "Free"
    assert state["status"] == "expired"


def test_reconcile_activates_without_browser_or_callback(db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    provider.confirm(payment)
    assert reconcile(db_session, provider) == 1
    assert current_subscription(db_session, 1)["name"] == "Pro"


def test_recovery_requires_verified_amount_and_reference(db_session, plan, provider):
    provider.fail_creation = True
    payment = purchase(db_session, plan, provider)
    pid = "recovered-id"
    provider.states[pid] = VerifiedPayment("SUCCESS", 1, payment["_id"])
    with pytest.raises(HTTPException):
        payments.recover(db_session, payment["_id"], pid, provider, 99)
    provider.states[pid] = VerifiedPayment("SUCCESS", payment["final_millimes"], payment["_id"])
    assert payments.recover(db_session, payment["_id"], pid, provider, 99)["status"] == "PAID"
    assert provider.verifications == 2  # rejected mismatch, then one valid verification


def test_anonymous_checkout_is_denied(client, plan, provider):
    response = client.post("/api/billing/checkout", json=payload(plan).model_dump(mode="json"), headers=HEADERS)
    assert response.status_code == 401
    assert provider.created == []


def test_user_price_tampering_and_admin_permissions(client, valid_payload, plan, provider):
    login(client, valid_payload)
    request = payload(plan).model_dump(mode="json")
    assert client.post("/api/billing/checkout", json={**request, "amount": 1}, headers=HEADERS).status_code == 422
    assert client.post("/api/admin/billing/plans", json={}, headers=HEADERS).status_code == 403
    assert client.get("/api/admin/billing/promotions").status_code == 403
    assert client.get("/api/admin/billing/transactions").status_code == 403
    assert provider.created == []


def test_csrf_and_quote_api(client, valid_payload, plan, provider):
    login(client, valid_payload)
    data = {"plan_id": plan["id"], "promo_code": ""}
    assert client.post("/api/billing/quote", json=data).status_code == 403
    assert client.post("/api/billing/quote", json=data, headers={**HEADERS, "Origin": "https://evil.test"}).status_code == 403
    result = client.post("/api/billing/quote", json=data, headers=HEADERS)
    assert result.status_code == 200
    assert result.json()["final_millimes"] == 27000


def test_callback_twice_and_forged_status(client, db_session, plan, provider):
    payment = purchase(db_session, plan, provider)
    reference, _, token = provider.created[0]
    path = f"/api/billing/callback/{reference}/{token}"
    assert client.post(f"/api/billing/callback/{reference}/fake", json={"status": "SUCCESS"}).status_code == 404
    # Forged body is ignored: provider is still pending.
    assert client.post(path, json={"status": "SUCCESS", "amount": 1}).status_code == 200
    assert current_subscription(db_session, 1)["name"] == "Free"
    db_session.billing_payments.update_one({"_id": reference}, {"$unset": {"verify_after": ""}})
    provider.confirm(payment)
    assert client.post(path, json={}).status_code == 200
    first = payments.find_payment(db_session, reference)
    assert client.post(path, json={}).status_code == 200
    assert payments.find_payment(db_session, reference)["subscription"] == first["subscription"]


def test_transaction_ownership(client, valid_payload, db_session, plan, provider):
    login(client, valid_payload)
    payment = purchase(db_session, plan, provider, user=999)
    assert client.get("/api/billing/transactions/" + payment["_id"]).status_code == 404
    assert client.post("/api/billing/transactions/" + payment["_id"] + "/verify", headers=HEADERS, json={}).status_code == 404


def test_authenticated_purchase_and_subscription_api(client, valid_payload, db_session, plan, provider):
    login(client, valid_payload)
    assert client.get("/api/billing/subscription").json()["name"] == "Free"
    response = client.post("/api/billing/checkout", json=payload(plan).model_dump(mode="json"), headers=HEADERS)
    assert response.status_code == 200
    payment = payments.find_payment(db_session, response.json()["id"])
    provider.confirm(payment)
    assert client.post("/api/billing/transactions/" + payment["_id"] + "/verify", json={}, headers=HEADERS).json()["status"] == "PAID"
    assert client.get("/api/billing/subscription").json()["name"] == "Pro"


def test_rate_limit_shared_in_database(db_session):
    from app.api.billing_security import rate_limit
    rate_limit(db_session, "checkout:1", 1)
    with pytest.raises(HTTPException) as exc:
        rate_limit(db_session, "checkout:1", 1)
    assert exc.value.status_code == 429


def test_callback_token_is_redacted_in_access_logs():
    import logging
    from app.core.billing_logging import BillingLogFilter
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, "%s %s", (
        "POST", "/api/billing/callback/12345678-1234-1234-1234-123456789abc/opaque-secret"), None)
    BillingLogFilter().filter(record)
    assert "opaque-secret" not in record.getMessage()
    assert "[redacted]" in record.getMessage()


@pytest.mark.parametrize("method,path", [
    ("post", "/api/admin/billing/plans"),
    ("put", "/api/admin/billing/plans/12345678-1234-1234-1234-123456789abc"),
    ("delete", "/api/admin/billing/plans/12345678-1234-1234-1234-123456789abc"),
    ("post", "/api/admin/billing/promotions"),
    ("put", "/api/admin/billing/promotions/12345678-1234-1234-1234-123456789abc"),
    ("post", "/api/admin/billing/promotions/generate-code"),
    ("post", "/api/admin/billing/transactions/12345678-1234-1234-1234-123456789abc/recover"),
])
def test_all_administrative_writes_require_admin(client, valid_payload, method, path):
    login(client, valid_payload)
    assert client.request(method, path, json={}, headers=HEADERS).status_code == 403


def test_admin_catalog_lifecycle(client, valid_payload, db_session):
    login(client, valid_payload)
    db_session.users.update_one({"email": valid_payload["email"]}, {"$set": {"role": "ADMIN"}})
    body = PlanInput(name="Business", slug="business", price_millimes=90000, active=True).model_dump(mode="json")
    response = client.post("/api/admin/billing/plans", json=body, headers=HEADERS)
    assert response.status_code == 200
    identifier = response.json()["id"]
    assert client.post("/api/admin/billing/plans", json=body, headers=HEADERS).status_code == 409
    body["discount_percent"] = 15
    assert client.put("/api/admin/billing/plans/" + identifier, json=body, headers=HEADERS).status_code == 200
    generated = client.post("/api/admin/billing/promotions/generate-code", json={}, headers=HEADERS).json()["code"]
    promo = PromotionInput(code=generated, value=20, plan_ids=[identifier], max_uses=2).model_dump(mode="json")
    saved = client.post("/api/admin/billing/promotions", json=promo, headers=HEADERS)
    assert saved.status_code == 200
    promo["active"] = False
    assert client.put("/api/admin/billing/promotions/" + saved.json()["id"], json=promo, headers=HEADERS).status_code == 200
    assert client.delete("/api/admin/billing/plans/" + identifier, headers=HEADERS).status_code == 200
    assert db_session.billing_plans.find_one({"_id": identifier})["archived"] is True
    assert client.get("/api/billing/plans").json() == []
    assert db_session.billing_audit.count_documents({"actor_id": {"$exists": True}}) >= 5


def test_missing_credentials_does_not_create_attempt(client, valid_payload, db_session, plan, monkeypatch):
    from app.core.config import settings
    login(client, valid_payload)
    monkeypatch.setattr(settings, "FLOUCI_PRIVATE_KEY", "")
    response = client.post("/api/billing/checkout", json=payload(plan).model_dump(mode="json"), headers=HEADERS)
    assert response.status_code == 503
    assert db_session.billing_payments.count_documents({}) == 0


def test_api_dates_carry_utc(client, valid_payload, db_session, plan, provider):
    login(client, valid_payload)
    response = client.post("/api/billing/checkout", json=payload(plan).model_dump(mode="json"), headers=HEADERS)
    assert response.json()["created_at"].endswith(("+00:00", "Z"))
