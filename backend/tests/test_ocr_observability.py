"""Observabilite OCR : compteurs, identifiant de requete, sonde de sante, routes admin (OCR-07)."""

import json
import logging
import threading

import httpx
import pytest

from app.core.config import settings
from app.services import admin_service, ocr_metrics, ocr_service

ADMIN_EMAIL = "admin@gmail.com"
ADMIN_PASSWORD = "admin123"
OCR_ENDPOINTS = ["/api/admin/ocr/metrics", "/api/admin/ocr/health"]


@pytest.fixture(autouse=True)
def _isolated_ocr_state(monkeypatch):
    ocr_service.close_client()
    monkeypatch.setattr(ocr_service, "_inference_slots", threading.BoundedSemaphore(1))
    monkeypatch.setattr(ocr_service, "_health_cache", None)
    ocr_metrics.reset()
    yield
    ocr_service.close_client()
    ocr_metrics.reset()


def _client_with(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _success(pages=1):
    return {
        "engine": "PaddleOCR-VL-1.5",
        "version": "1.5",
        "errorCode": 0,
        "pages": [
            {"pageNumber": n, "width": 100, "height": 100, "blocks": [{"text": "Texte", "label": "text"}]}
            for n in range(1, pages + 1)
        ],
    }


def _count(snapshot, file_type, outcome):
    for row in snapshot["ocr_requests_total"]:
        if row["file_type"] == file_type and row["outcome"] == outcome:
            return row["count"]
    return 0


# --- compteurs -----------------------------------------------------------------


def test_success_is_counted_with_pages_bytes_and_duration(monkeypatch):
    monkeypatch.setattr(ocr_service, "_client", _client_with(lambda r: httpx.Response(200, json=_success(2))))

    ocr_service.extract_document(b"x" * 1234, "image")
    snapshot = ocr_metrics.snapshot()

    assert _count(snapshot, "image", "ok") == 1
    assert snapshot["ocr_pages_total"] == 2
    assert snapshot["ocr_input_bytes"] == {"sum": 1234, "count": 1}
    assert snapshot["ocr_duration_seconds"]["count"] == 1
    assert snapshot["ocr_failures_total"] == {}
    # Histogramme cumulatif : la derniere classe (+Inf) contient toutes les mesures.
    assert snapshot["ocr_duration_seconds"]["buckets"][-1] == {"le": "+Inf", "count": 1}


@pytest.mark.parametrize(
    ("response", "outcome"),
    [
        (httpx.Response(429), "busy"),
        (httpx.Response(504), "timeout"),
        (httpx.Response(503), "unavailable"),
        (httpx.Response(422, json={"detail": {"reason": "unreadable"}}), "rejected"),
        (httpx.Response(500), "execution"),
    ],
)
def test_failures_are_counted_by_kind(monkeypatch, response, outcome):
    monkeypatch.setattr(ocr_service, "_client", _client_with(lambda r: response))

    with pytest.raises(ocr_service.OCRError):
        ocr_service.extract_document(b"image", "pdf")
    snapshot = ocr_metrics.snapshot()

    assert _count(snapshot, "pdf", outcome) == 1
    assert snapshot["ocr_failures_total"] == {outcome: 1}
    assert snapshot["ocr_pages_total"] == 0


def test_local_busy_refusal_is_counted_without_duration(monkeypatch):
    monkeypatch.setattr(ocr_service, "_client", _client_with(lambda r: httpx.Response(200, json=_success())))
    assert ocr_service._inference_slots.acquire(blocking=False)
    try:
        with pytest.raises(ocr_service.OCRBusyError):
            ocr_service.extract_document(b"image", "image")
    finally:
        ocr_service._inference_slots.release()
    snapshot = ocr_metrics.snapshot()

    assert _count(snapshot, "image", "busy") == 1
    assert snapshot["ocr_duration_seconds"]["count"] == 0


def test_network_failure_and_timeout_are_counted(monkeypatch):
    def unreachable(request):
        raise httpx.ConnectError("refuse")

    monkeypatch.setattr(ocr_service, "_client", _client_with(unreachable))
    with pytest.raises(ocr_service.OCRUnavailableError):
        ocr_service.extract_document(b"image", "image")

    def slow(request):
        raise httpx.ReadTimeout("trop long")

    monkeypatch.setattr(ocr_service, "_client", _client_with(slow))
    with pytest.raises(ocr_service.OCRTimeoutError):
        ocr_service.extract_document(b"image", "image")

    snapshot = ocr_metrics.snapshot()
    assert snapshot["ocr_failures_total"] == {"timeout": 1, "unavailable": 1}


def test_metrics_contain_no_document_or_user_data(monkeypatch):
    monkeypatch.setattr(ocr_service, "_client", _client_with(lambda r: httpx.Response(200, json=_success())))
    ocr_service.extract_document(b"CONTENU-PRIVE", "image")

    assert "CONTENU-PRIVE" not in json.dumps(ocr_metrics.snapshot())


def test_histogram_buckets_are_cumulative():
    ocr_metrics.record("pdf", "ok", 3.0, 1, 10)
    ocr_metrics.record("pdf", "ok", 20.0, 1, 10)
    ocr_metrics.record("pdf", "ok", 5000.0, 1, 10)

    buckets = {b["le"]: b["count"] for b in ocr_metrics.snapshot()["ocr_duration_seconds"]["buckets"]}

    assert buckets[5] == 1
    assert buckets[30] == 2
    assert buckets["+Inf"] == 3


# --- identifiant de requete -------------------------------------------------------


class _ListHandler(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.INFO)
        self.messages = []

    def emit(self, record):
        self.messages.append(record.getMessage())


def test_request_id_is_forwarded_to_the_runtime_and_logged(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["rid"] = request.headers.get("x-request-id")
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    # Le logger "tunwork" ne propage pas (voir main._configure_logging) : un
    # handler direct est necessaire, `caplog` ne verrait rien.
    capture = _ListHandler()
    target = logging.getLogger("tunwork.ocr")
    target.addHandler(capture)
    target.setLevel(logging.INFO)
    token = ocr_service.set_request_id("a" * 32)
    try:
        ocr_service.extract_document(b"image", "image")
    finally:
        ocr_service._request_id.reset(token)
        target.removeHandler(capture)

    assert seen["rid"] == "a" * 32
    assert any("rid=" + "a" * 32 in message for message in capture.messages)


def test_no_request_id_header_when_none_is_set(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(request.headers)
        return httpx.Response(200, json=_success())

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    ocr_service.extract_document(b"image", "image")

    assert "x-request-id" not in seen["headers"]


# --- sonde de sante ------------------------------------------------------------------


def test_runtime_health_reports_state_and_hides_the_url(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(
            200, json={"status": "ok", "engine": "PaddleOCR-VL-1.5", "version": "1.5", "device": "cpu", "busy": False}
        )

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    result = ocr_service.runtime_health()

    assert result == {
        "reachable": True, "engine": "PaddleOCR-VL-1.5", "version": "1.5", "device": "cpu", "busy": False
    }
    assert calls[0].endswith("/health")
    assert settings.OCR_SERVICE_URL not in json.dumps(result)


def test_runtime_health_is_cached_for_ten_seconds(monkeypatch):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(200, json={"status": "ok", "engine": "e", "version": "1", "device": "cpu"})

    monkeypatch.setattr(ocr_service, "_client", _client_with(handler))
    ocr_service.runtime_health()
    ocr_service.runtime_health()
    assert len(calls) == 1

    ocr_service.runtime_health(force=True)
    assert len(calls) == 2


def test_runtime_health_when_unreachable(monkeypatch):
    def unreachable(request):
        raise httpx.ConnectError("refuse")

    monkeypatch.setattr(ocr_service, "_client", _client_with(unreachable))

    assert ocr_service.runtime_health()["reachable"] is False


# --- routes admin ---------------------------------------------------------------------


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


@pytest.mark.parametrize("path", OCR_ENDPOINTS)
def test_admin_ocr_routes_require_a_session(client, path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("path", OCR_ENDPOINTS)
def test_admin_ocr_routes_reject_non_admin_users(client, valid_payload, path):
    _register_and_login(client, valid_payload)

    assert client.get(path).status_code == 403


def test_admin_can_read_metrics_and_health(client, db_session, monkeypatch):
    admin_service.ensure_admin_user(db_session, ADMIN_EMAIL, ADMIN_PASSWORD)
    client.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    monkeypatch.setattr(
        ocr_service,
        "_client",
        _client_with(
            lambda r: httpx.Response(200, json={"status": "ok", "engine": "e", "version": "1", "device": "cpu"})
        ),
    )
    ocr_metrics.record("pdf", "ok", 12.0, 3, 2048)

    metrics = client.get("/api/admin/ocr/metrics")
    health = client.get("/api/admin/ocr/health")

    assert metrics.status_code == 200
    assert metrics.json()["ocr_pages_total"] == 3
    assert health.status_code == 200
    assert health.json()["reachable"] is True
