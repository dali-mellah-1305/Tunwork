import pytest
from app.services import ocr_service


def test_native_layout_order_and_unknown_confidence():
    doc = ocr_service._normalise_response({"version": "1.5", "pages": [{
        "pageNumber": 1, "width": 1000, "height": 1500,
        "blocks": [
            {"label": "doc_title", "text": "Camille", "bbox": [500, 0, 900, 50]},
            {"label": "text", "text": "Python", "bbox": [0, 100, 200, 200]},
        ]}]})
    assert doc.engine == "PaddleOCR-VL-1.5"
    assert [b.text for b in doc.pages[0].blocks] == ["Camille", "Python"]
    assert doc.pages[0].blocks[0].label == "doc_title"
    assert doc.pages[0].blocks[1].block_id == "p1:b02"
    assert all(b.ocr_confidence is None for b in doc.pages[0].blocks)
    assert "[p1:b01|label=doc_title]" in doc.raw_text


@pytest.mark.parametrize("blocks", [None, {}, [None], [{"text": 123}]])
def test_malformed_layout_rejected(blocks):
    with pytest.raises(ocr_service.OCRExecutionError):
        ocr_service._normalise_response({"pages": [{"blocks": blocks}]})
