"""Tests de l'endpoint POST /ocr de server.py, avec de faux moteurs PaddleOCR.

Aucun modele n'est charge : `paddleocr` est remplace par un double avant
l'import de `server` (moteur par defaut de runtime_config.yaml : pp-ocr). Lancer
avec le venv du runtime :
    ocr-runtime\\.venv\\Scripts\\python.exe -m unittest discover -s ocr-runtime/tests -v
"""

import base64
import io
import math
import os
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import fitz  # noqa: E402
import numpy as np  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from PIL import Image  # noqa: E402


class FakeEngine:
    """Double de PaddleOCR (PP-OCR) : une ligne reconnue par page."""

    def __init__(self):
        self.calls = 0
        self.delay = 0.0
        self.kwargs = None

    def predict(self, image, **kwargs):
        self.calls += 1
        time.sleep(self.delay)
        return [{
            "rec_texts": ["Texte", "  "],
            "rec_scores": [0.98, 0.5],
            "rec_boxes": [[0, 0, 10, 10], [0, 20, 10, 30]],
            "doc_preprocessor_res": {},
        }]


class FakeVLEngine:
    def predict(self, image, **kwargs):
        block = {"block_content": "Bloc VL", "block_label": "text", "block_bbox": [0, 0, 10, 10]}
        return [SimpleNamespace(json={"res": {"parsing_res_list": [block]}})]


ENGINE = FakeEngine()


def _fake_paddleocr(**kwargs):
    ENGINE.kwargs = kwargs
    return ENGINE


sys.modules["paddleocr"] = SimpleNamespace(
    PaddleOCR=_fake_paddleocr, PaddleOCRVL=lambda **kwargs: FakeVLEngine(), __version__="test"
)

import pipeline  # noqa: E402
import preprocessing  # noqa: E402
import server  # noqa: E402


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _pdf(pages=1, size=(595, 842)):
    document = fitz.open()
    for _ in range(pages):
        document.new_page(width=size[0], height=size[1])
    data = document.tobytes()
    document.close()
    return data


def _png():
    buffer = io.BytesIO()
    Image.new("RGB", (200, 120), "white").save(buffer, format="PNG")
    return buffer.getvalue()


def _request(data: bytes, file_type: int, **extra):
    return server.OcrRequest(file=_b64(data), fileType=file_type, **extra)


def _detail(error: HTTPException):
    return error.detail["reason"] if isinstance(error.detail, dict) else error.detail


class RuntimeEndpointTests(unittest.TestCase):
    def setUp(self):
        ENGINE.calls = 0
        ENGINE.delay = 0.0
        # Etat initial garanti : slot libre.
        self.assertTrue(server._inference_slot.acquire(blocking=False))
        server._inference_slot.release()

    def assertSlotIsFree(self):
        self.assertTrue(server._inference_slot.acquire(blocking=False), "slot d'inference reste verrouille")
        server._inference_slot.release()

    # --- succes -------------------------------------------------------------
    def test_image_returns_one_page_with_positioned_lines(self):
        body = server.ocr(_request(_png(), 1))
        self.assertEqual(body["errorCode"], 0)
        self.assertEqual(body["engine"], "PaddleOCR PP-OCRv5")
        self.assertEqual(len(body["pages"]), 1)
        page = body["pages"][0]
        # Ligne vide ecartee ; confiance de reconnaissance reelle conservee.
        self.assertEqual(page["lines"], [{"text": "Texte", "confidence": 0.98, "bbox": [0.0, 0.0, 10.0, 10.0]}])
        self.assertGreater(page["width"], 0)
        self.assertEqual(set(body["timings"]), {"render_ms", "preprocess_ms", "ocr_ms"})
        self.assertSlotIsFree()

    def test_ppocr_engine_disables_modules_useless_for_cvs(self):
        self.assertIs(ENGINE.kwargs["use_doc_unwarping"], False)
        self.assertIs(ENGINE.kwargs["use_textline_orientation"], False)
        self.assertIs(ENGINE.kwargs["enable_mkldnn"], False)
        self.assertEqual(ENGINE.kwargs["text_recognition_model_name"], "latin_PP-OCRv5_mobile_rec")

    def test_vl_engine_still_returns_native_blocks(self):
        engine = pipeline.create_pipeline({"engine": "vl-1.5", "device": "cpu"})
        result = engine.run(np.zeros((20, 30, 3), dtype=np.uint8), correct_orientation=True)
        self.assertEqual(result["blocks"][0]["text"], "Bloc VL")
        self.assertEqual((result["width"], result["height"]), (30, 20))

    def test_unknown_engine_is_refused_at_startup(self):
        with self.assertRaises(ValueError):
            pipeline.create_pipeline({"engine": "tesseract"})

    def test_pages_are_processed_in_parallel_and_returned_in_order(self):
        extra = pipeline.create_pipeline({"engine": "pp-ocr"})
        server._engines.put(extra)
        try:
            with mock.patch.object(server, "_page_workers", 2):
                body = server.ocr(_request(_pdf(pages=3), 0))
        finally:
            server._engines.get()
        self.assertEqual([page["pageNumber"] for page in body["pages"]], [1, 2, 3])
        self.assertEqual(ENGINE.calls, 3)
        self.assertSlotIsFree()

    def test_oversized_photo_is_downscaled_and_small_capture_upscaled(self):
        big = np.full((4000, 3000, 3), 255, dtype=np.uint8)
        small = np.full((800, 600, 3), 255, dtype=np.uint8)
        self.assertEqual(max(preprocessing.preprocess(big, correct_orientation=False).shape[:2]), 3000)
        self.assertEqual(max(preprocessing.preprocess(small, correct_orientation=False).shape[:2]), 2000)

    # --- raisons de rejet (OCR-04) -------------------------------------------
    def test_422_errors_carry_a_stable_reason(self):
        cases = [
            (server.OcrRequest(file=_b64(b"x"), fileType=7), "invalid_file_type"),
            (server.OcrRequest(file="%%%pas-du-base64%%%", fileType=1), "invalid_base64"),
            (_request(b"pas un pdf", 0), "unreadable"),
            (_request(b"pas une image", 1), "unreadable"),
            (_request(_pdf(pages=6), 0), "too_many_pages"),
            (_request(_pdf(size=(14400, 14400)), 0), "page_too_large"),
        ]
        for payload, reason in cases:
            with self.subTest(reason=reason):
                with self.assertRaises(HTTPException) as caught:
                    server.ocr(payload)
                self.assertEqual(caught.exception.status_code, 422)
                self.assertEqual(_detail(caught.exception), reason)
        self.assertEqual(ENGINE.calls, 0)
        self.assertSlotIsFree()

    # --- deadline (OCR-03) ---------------------------------------------------
    def test_deadline_is_checked_between_pages_and_releases_the_slot(self):
        ENGINE.delay = 0.2
        with mock.patch.object(server, "_page_workers", 1):
            with self.assertRaises(HTTPException) as caught:
                server.ocr(_request(_pdf(pages=3), 0, deadlineSeconds=0.05))
        self.assertEqual(caught.exception.status_code, 504)
        self.assertEqual(_detail(caught.exception), "deadline_exceeded")
        self.assertEqual(ENGINE.calls, 1)  # la premiere page est toujours traitee
        self.assertSlotIsFree()

    def test_parallel_mode_checks_the_deadline_before_starting_ocr(self):
        with mock.patch.object(server, "preprocess", side_effect=lambda image, **kwargs: time.sleep(0.05) or image):
            with self.assertRaises(HTTPException) as caught:
                server.ocr(_request(_pdf(pages=3), 0, deadlineSeconds=0.01))
        self.assertEqual(_detail(caught.exception), "deadline_exceeded")
        self.assertEqual(ENGINE.calls, 0)
        self.assertSlotIsFree()

    def test_generous_deadline_does_not_interfere(self):
        body = server.ocr(_request(_pdf(pages=2), 0, deadlineSeconds=60))
        self.assertEqual(len(body["pages"]), 2)

    def test_no_deadline_means_no_limit(self):
        ENGINE.delay = 0.05
        body = server.ocr(_request(_pdf(pages=2), 0))
        self.assertEqual(len(body["pages"]), 2)

    # --- limite de pages commune (OCR-15) ---------------------------------------
    def test_caller_max_pages_lowers_the_runtime_limit(self):
        with self.assertRaises(HTTPException) as caught:
            server.ocr(_request(_pdf(pages=3), 0, maxPages=2))
        self.assertEqual(_detail(caught.exception), "too_many_pages")
        self.assertSlotIsFree()

    def test_caller_cannot_raise_the_runtime_limit(self):
        limit = int(server._config.get("max_pages", 5))
        with self.assertRaises(HTTPException) as caught:
            server.ocr(_request(_pdf(pages=limit + 1), 0, maxPages=limit + 10))
        self.assertEqual(_detail(caught.exception), "too_many_pages")

    def test_caller_max_pages_equal_to_page_count_is_accepted(self):
        body = server.ocr(_request(_pdf(pages=2), 0, maxPages=2))
        self.assertEqual(len(body["pages"]), 2)

    # --- slot avant allocation (OCR-10) ----------------------------------------
    def test_busy_request_is_refused_before_any_decode_or_rasterization(self):
        self.assertTrue(server._inference_slot.acquire(blocking=False))
        try:
            with mock.patch.object(server, "rasterize_pdf") as raster, mock.patch.object(
                server, "decode_image"
            ) as decode:
                with self.assertRaises(HTTPException) as caught:
                    server.ocr(_request(_pdf(), 0))
                with self.assertRaises(HTTPException):
                    server.ocr(_request(_png(), 1))
            self.assertEqual(caught.exception.status_code, 429)
            raster.assert_not_called()
            decode.assert_not_called()
        finally:
            server._inference_slot.release()

    def test_decode_failure_releases_the_slot(self):
        with self.assertRaises(HTTPException):
            server.ocr(_request(b"pas un pdf", 0))
        self.assertSlotIsFree()
        self.assertFalse(server._busy.is_set())

    # --- occupation ----------------------------------------------------------
    def test_second_request_is_refused_with_429_while_busy(self):
        self.assertTrue(server._inference_slot.acquire(blocking=False))
        try:
            with self.assertRaises(HTTPException) as caught:
                server.ocr(_request(_png(), 1))
            self.assertEqual(caught.exception.status_code, 429)
        finally:
            server._inference_slot.release()

    # --- authentification et limite d'entree (OCR-06) ------------------------
    def test_token_dependency_is_inactive_without_configured_token(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("OCR_RUNTIME_TOKEN", None)
            self.assertIsNone(server._require_token(None))
            self.assertIsNone(server._require_token("n-importe-quoi"))

    def test_token_dependency_rejects_missing_or_wrong_token(self):
        with mock.patch.dict(os.environ, {"OCR_RUNTIME_TOKEN": "secret-de-test"}):
            for candidate in (None, "", "mauvais"):
                with self.subTest(candidate=candidate):
                    with self.assertRaises(HTTPException) as caught:
                        server._require_token(candidate)
                    self.assertEqual(caught.exception.status_code, 401)
            self.assertIsNone(server._require_token("secret-de-test"))

    def test_post_ocr_route_is_protected_by_the_token_dependency(self):
        route = next(r for r in server.app.routes if getattr(r, "path", "") == "/ocr")
        calls = [dependency.call for dependency in route.dependant.dependencies]
        self.assertIn(server._require_token, calls)
        health = next(r for r in server.app.routes if getattr(r, "path", "") == "/health")
        self.assertNotIn(server._require_token, [d.call for d in health.dependant.dependencies])

    def test_oversized_base64_is_rejected_before_decoding(self):
        limit = server._config.get("max_input_bytes", 10 * 1024 * 1024)
        huge = "A" * (math.ceil(limit * 4 / 3) + 8)
        with mock.patch.object(server.base64, "b64decode") as decode:
            with self.assertRaises(HTTPException) as caught:
                server.ocr(server.OcrRequest(file=huge, fileType=1))
        self.assertEqual(caught.exception.status_code, 413)
        self.assertEqual(_detail(caught.exception), "input_too_large")
        decode.assert_not_called()


class HttpLevelTests(unittest.TestCase):
    """Parcours HTTP complet (en-tetes, dependances, routes) via TestClient."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient

        cls.http = TestClient(server.app, raise_server_exceptions=False)

    def setUp(self):
        ENGINE.calls = 0
        ENGINE.delay = 0.0
        os.environ.pop("OCR_RUNTIME_TOKEN", None)

    def tearDown(self):
        os.environ.pop("OCR_RUNTIME_TOKEN", None)

    def _post(self, headers=None, **extra):
        body = {"file": _b64(_png()), "fileType": 1, **extra}
        return self.http.post("/ocr", json=body, headers=headers or {})

    def test_health_and_ready_report_state_and_limits(self):
        for path in ("/health", "/ready"):
            with self.subTest(path=path):
                body = self.http.get(path).json()
                self.assertEqual(body["status"], "ok")
                self.assertIs(body["busy"], False)
                self.assertEqual(body["maxPages"], server._config.get("max_pages", 5))
                self.assertEqual(body["pipeline_version"], "pp-ocr")
                self.assertEqual(body["device"], "cpu")

    def test_health_reports_busy_during_inference(self):
        seen = []
        original = ENGINE.predict

        def spy(image, **kwargs):
            seen.append(self.http.get("/health").json()["busy"])
            return original(image, **kwargs)

        ENGINE.predict = spy
        try:
            self.assertEqual(self._post().status_code, 200)
        finally:
            ENGINE.predict = original
        self.assertEqual(seen, [True])
        self.assertIs(self.http.get("/health").json()["busy"], False)

    def test_valid_request_id_is_reused_in_logs(self):
        rid = "0123456789abcdef0123456789abcdef"
        with self.assertLogs("ocr_runtime", level="INFO") as logs:
            self.assertEqual(self._post(headers={"X-Request-Id": rid}).status_code, 200)
        self.assertTrue(any("rid=" + rid in line for line in logs.output), logs.output)

    def test_invalid_request_id_is_ignored(self):
        with self.assertLogs("ocr_runtime", level="INFO") as logs:
            self._post(headers={"X-Request-Id": "<script>alert(1)</script>"})
        joined = "\n".join(logs.output)
        self.assertIn("rid=-", joined)
        self.assertNotIn("script", joined)

    def test_token_is_enforced_over_http_but_health_stays_public(self):
        os.environ["OCR_RUNTIME_TOKEN"] = "secret-de-test"
        self.assertEqual(self._post().status_code, 401)
        self.assertEqual(self._post(headers={"X-OCR-Token": "mauvais"}).status_code, 401)
        self.assertEqual(self._post(headers={"X-OCR-Token": "secret-de-test"}).status_code, 200)
        self.assertEqual(self.http.get("/health").status_code, 200)
        self.assertEqual(ENGINE.calls, 1)


if __name__ == "__main__":
    unittest.main()
