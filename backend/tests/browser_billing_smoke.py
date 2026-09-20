"""Browser smoke test against a running frontend; every API/payment call is mocked.

Run from backend: python -m tests.browser_billing_smoke http://localhost:3101
Screenshots go to a temporary directory. No user account or payment is created.
"""
import json
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from PIL import Image


def run(base):
    identifier = "12345678-1234-1234-1234-123456789abc"
    transaction = "abcdefab-1234-1234-1234-123456789abc"
    user = {"id": 1, "full_name": "Utilisateur de test", "email": "buyer@example.com",
            "role": "USER", "is_active": True, "created_at": "2026-09-12T10:00:00Z"}
    pro = {"id": identifier, "name": "Pro", "slug": "pro", "description": "Pack de démonstration pour le test visuel.",
           "price_millimes": 30000, "currency": "TND", "duration_days": 30, "features": ["Fonctionnalité de démonstration"],
           "active": True, "display_order": 1, "badge": "Populaire", "discount_percent": 0}
    plans = [{**pro, "id": str(uuid4()), "name": "Free", "slug": "free", "price_millimes": 0, "badge": ""}, pro]
    promos = []
    state = {"logged_in": False, "paid": False}
    errors = []
    output = Path(tempfile.mkdtemp(prefix="tunwork-billing-qa-"))

    print("Screenshots:", output, flush=True)

    def payment():
        return {"id": transaction, "user_id": 1, "plan_id": identifier, "plan": pro,
                "amount_millimes": 30000, "discount_millimes": 6000, "final_millimes": 24000, "currency": "TND",
                "status": "PAID" if state["paid"] else "PENDING", "created_at": "2026-09-12T10:00:00Z",
                "checkout_url": "https://flouci.com/pay/browser-test"}

    def api(route):
        request = route.request
        path = urlparse(request.url).path
        status = 200
        data = {}
        if path == "/api/auth/me":
            data, status = (user, 200) if state["logged_in"] else ({"message": "Non connecté"}, 401)
        elif path == "/api/auth/login":
            state["logged_in"] = True
            data = {"user": user, "access_token": "mock-only", "token_type": "bearer"}
        elif path == "/api/billing/plans":
            data = plans
        elif path == "/api/billing/quote":
            body = request.post_data_json
            data = {"amount_millimes": 30000, "discount_millimes": 6000 if body["promo_code"] else 0,
                    "final_millimes": 24000 if body["promo_code"] else 30000, "currency": "TND"}
        elif path == "/api/billing/checkout":
            assert set(request.post_data_json) == {"plan_id", "promo_code", "idempotency_key"}
            assert request.headers["x-billing-request"] == "1"
            data = payment()
        elif path == "/api/billing/subscription":
            data = {"name": "Pro" if state["paid"] else "Free", "slug": "pro" if state["paid"] else "free",
                    "status": "active", "ends_at": "2030-10-12T10:00:00Z" if state["paid"] else None}
        elif path == "/api/billing/transactions":
            data = {"items": [payment()], "page": 1, "total": 1}
        elif path.startswith("/api/billing/transactions/"):
            data = payment()
        elif path == "/api/admin/billing/plans":
            if request.method == "POST":
                data = {"id": str(uuid4()), **request.post_data_json}
                plans.append(data)
            else:
                data = plans
        elif path == "/api/admin/billing/promotions/generate-code":
            data = {"code": "TW-BROWSER20"}
        elif path == "/api/admin/billing/promotions":
            if request.method == "POST":
                data = {"id": str(uuid4()), "reserved_uses": 0, "paid_uses": 0, **request.post_data_json}
                promos.append(data)
            else:
                data = {"items": promos, "total": len(promos), "page": 1}
        elif path == "/api/admin/billing/transactions":
            data = {"items": [payment()], "page": 1, "total": 1}
        elif "notifications" in path:
            data = {"items": [], "unread_count": 0, "total": 0}
        route.fulfill(status=status, content_type="application/json", body=json.dumps(data))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1000})
        page.set_default_timeout(10000)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("**/api/**", api)
        page.route("https://flouci.com/**", lambda route: route.fulfill(body="<h1>Mock gateway</h1>", content_type="text/html"))
        page.goto(base)
        page.get_by_role("button", name="Choisir Pro").click()
        expect(page).to_have_url(__import__("re").compile(r"/login\?next="))
        page.get_by_label("Email", exact=True).fill("buyer@example.com")
        page.get_by_label("Mot de passe", exact=True).fill("Password123")
        page.get_by_role("button", name="Se connecter", exact=True).click()
        expect(page.get_by_role("heading", name="Choisir Pro")).to_be_visible()
        page.get_by_label("Code promotionnel (facultatif)").fill("WELCOME20")
        page.get_by_role("button", name="Recalculer le prix").click()
        expect(page.get_by_role("button", name="Payer avec Flouci")).to_be_enabled()
        page.screenshot(path=str(output / "checkout-desktop.png"), full_page=True)
        page.get_by_role("button", name="Payer avec Flouci").click()
        expect(page).to_have_url("https://flouci.com/pay/browser-test")
        page.goto(base + "/payment/return?transaction=" + transaction + "&result=success")
        expect(page.get_by_role("heading", name="En attente")).to_be_visible()
        assert page.get_by_text("Votre abonnement est actif.", exact=False).count() == 0
        state["paid"] = True
        page.reload()
        expect(page.get_by_role("heading", name="Payé")).to_be_visible()
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(base + "/dashboard/subscription")
        expect(page.get_by_role("heading", name="Mon abonnement", exact=True)).to_be_visible()
        expect(page.get_by_text("Pro", exact=True).first).to_be_visible()
        assert page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) <= window.innerWidth"), "Mobile user dashboard overflows"
        page.screenshot(path=str(output / "subscription-mobile.png"), full_page=True)
        user["role"] = "ADMIN"
        page.set_viewport_size({"width": 1440, "height": 1000})
        page.goto(base + "/admin/billing")
        expect(page.get_by_role("heading", name="Gestion des packs")).to_be_visible()
        page.get_by_label("Nom", exact=True).fill("Business test")
        page.get_by_label("Slug", exact=True).fill("business-test")
        page.get_by_role("button", name="Enregistrer le pack").click()
        expect(page.get_by_text("Pack enregistré.", exact=True)).to_be_visible()
        page.get_by_role("tab", name="Codes promotionnels", exact=True).click()
        page.get_by_role("button", name="Générer un code aléatoire").click()
        expect(page.get_by_label("Code", exact=True)).to_have_value("TW-BROWSER20")
        page.get_by_role("button", name="Enregistrer le code", exact=True).click()
        expect(page.get_by_text("Code enregistré.", exact=True)).to_be_visible()
        page.screenshot(path=str(output / "promotions-desktop.png"), full_page=True)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) <= window.innerWidth"), "Mobile admin overflows"
        page.screenshot(path=str(output / "promotions-mobile.png"), full_page=True)
        for name in ("subscription-mobile.png", "promotions-mobile.png"):
            with Image.open(output / name) as capture:
                assert capture.width == 390, (name, capture.size)
        assert not errors, errors
        browser.close()
    print("Browser smoke passed: login continuation, checkout, server-confirmed return, plan display, admin forms, desktop/mobile.")
    print("Screenshots:", output)


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3101")
