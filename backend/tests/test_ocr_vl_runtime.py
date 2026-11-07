"""Exercise the runtime adapters without downloading model weights."""
import runpy
import sys
from pathlib import Path
from types import SimpleNamespace

RUNTIME = Path(__file__).resolve().parents[2] / "ocr-runtime"


def _factory(monkeypatch, **fakes):
    monkeypatch.setitem(sys.modules, "paddleocr", SimpleNamespace(**fakes))
    return runpy.run_path(str(RUNTIME / "pipeline.py"))["create_pipeline"]


def test_factory_explicitly_pins_v15(monkeypatch):
    calls = []
    factory = _factory(monkeypatch, PaddleOCRVL=lambda **kw: calls.append(kw))
    factory({"engine": "vl-1.5", "device": "cpu"})
    assert calls[0]["pipeline_version"] == "v1.5"
    assert calls[0]["use_layout_detection"] is True


def test_default_engine_is_ppocr_with_explicit_models(monkeypatch):
    calls = []
    factory = _factory(monkeypatch, PaddleOCR=lambda **kw: calls.append(kw))
    factory({"device": "cpu"})
    assert calls[0]["text_detection_model_name"] == "PP-OCRv5_mobile_det"
    assert calls[0]["text_recognition_model_name"] == "latin_PP-OCRv5_mobile_rec"


def test_result_adapter_preserves_layout_without_inventing_scores(monkeypatch):
    calls = []
    result = SimpleNamespace(json={"res": {"parsing_res_list": [
        {"block_content": "Camille", "block_label": "doc_title", "block_bbox": [50, 0, 90, 10]},
        {"block_content": "Python", "block_label": "text", "block_bbox": [0, 20, 40, 30]},
    ]}})

    def predict(image, **kw):
        calls.append(kw)
        return [result]

    factory = _factory(monkeypatch, PaddleOCRVL=lambda **kw: SimpleNamespace(predict=predict))
    blocks = factory({"engine": "vl-1.5"}).run(SimpleNamespace(shape=(10, 20, 3)), False)["blocks"]
    assert [b["text"] for b in blocks] == ["Camille", "Python"]
    assert blocks[0]["label"] == "doc_title"
    assert blocks[0]["bbox"] == [50, 0, 90, 10]
    assert all(b["ocrConfidence"] is None for b in blocks)
    assert calls[0]["use_doc_orientation_classify"] is False
