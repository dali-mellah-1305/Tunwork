"""Adapter contract tests using official documented v2 envelopes."""
import httpx
import pytest

from app.core.config import settings
from app.services.flouci_provider import FlouciPaymentProvider, ProviderError


@pytest.fixture
def adapter(monkeypatch):
    monkeypatch.setattr(settings, "FLOUCI_PUBLIC_KEY", "test-public")
    monkeypatch.setattr(settings, "FLOUCI_PRIVATE_KEY", "test-private")
    return FlouciPaymentProvider()


def test_generate_uses_v2_auth_millimes_and_return_urls(adapter, monkeypatch):
    requests = []
    client_type = httpx.Client
    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"result": {"success": True, "payment_id": "provider-id", "link": "https://flouci.com/pay/provider-id", "developer_tracking_id": "internal"}})
    monkeypatch.setattr("app.services.flouci_provider.httpx.Client", lambda **kwargs: client_type(transport=httpx.MockTransport(handler), **kwargs))
    payment = adapter.create("internal", 1250, "callback-secret")
    assert payment.payment_id == "provider-id"
    assert str(requests[0].url) == "https://developers.flouci.com/api/v2/generate_payment"
    assert requests[0].headers["authorization"] == "Bearer test-public:test-private"
    import json
    body = json.loads(requests[0].content)
    assert body["amount"] == "1250"
    assert body["developer_tracking_id"] == "internal"
    assert "/payment/return?transaction=internal" in body["success_link"]
    assert "/billing/callback/internal/callback-secret" in body["webhook"]


def test_verify_official_envelope(adapter, monkeypatch):
    monkeypatch.setattr(adapter, "_request", lambda *a, **k: {"success": True, "result": {"status": "SUCCESS", "amount": 1250, "developer_tracking_id": "internal"}})
    verified = adapter.verify("provider-id")
    assert (verified.status, verified.amount, verified.reference) == ("SUCCESS", 1250, "internal")


@pytest.mark.parametrize("body", [
    {"success": False, "result": {"status": "SUCCESS", "amount": 1250, "developer_tracking_id": "internal"}},
    {"success": True, "result": {"status": "SUCCESS", "amount": "1250", "developer_tracking_id": "internal"}},
    {"success": True, "result": {"status": "UNKNOWN", "amount": 1250, "developer_tracking_id": "internal"}},
    {"success": True, "result": {"status": "SUCCESS", "amount": 1250}},
])
def test_fail_closed_on_invalid_verification(adapter, monkeypatch, body):
    monkeypatch.setattr(adapter, "_request", lambda *a, **k: body)
    with pytest.raises(ProviderError):
        adapter.verify("provider-id")


@pytest.mark.parametrize("url", ["http://flouci.com/pay/id", "https://flouci.com.evil.test/pay/id", "javascript:alert(1)", "https://evil.test"])
def test_checkout_url_is_validated(adapter, monkeypatch, url):
    monkeypatch.setattr(adapter, "_request", lambda *a, **k: {"result": {"success": True, "payment_id": "id", "link": url, "developer_tracking_id": "internal"}})
    with pytest.raises(ProviderError):
        adapter.create("internal", 1250, "token")


def test_network_error_is_sanitized(adapter, monkeypatch):
    client_type = httpx.Client
    def handler(request):
        raise httpx.ReadTimeout("SECRET_PROVIDER_INTERNAL", request=request)
    monkeypatch.setattr("app.services.flouci_provider.httpx.Client", lambda **kwargs: client_type(transport=httpx.MockTransport(handler), **kwargs))
    with pytest.raises(ProviderError) as error:
        adapter.verify("id")
    assert "SECRET" not in str(error.value)


def test_missing_keys_fail_without_network(monkeypatch):
    monkeypatch.setattr(settings, "FLOUCI_PRIVATE_KEY", "")
    with pytest.raises(ProviderError):
        FlouciPaymentProvider()
