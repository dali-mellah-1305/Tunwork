# PaddleOCR runtime (PP-OCRv5 on CPU by default, VL-1.5 optional)

## Architecture

The frontend posts the file to `POST /api/cv/import/jobs` (202 + `job_id`) and
polls `GET /api/cv/import/jobs/{job_id}`; the backend runs the pipeline in a
background thread pool, bounded by `CV_IMPORT_TIMEOUT_SECONDS` (120 s), and
stores the validated JSON draft in MongoDB (`cv_import_jobs`, TTL 24 h).
The historical synchronous `POST /api/cv/import` is kept for compatibility.

Routing (backend `cv_import_service`): DOCX (python-docx) and DOC (Word 97-2003
piece table, `legacy_doc.py`) are read natively; a PDF is analysed page by page
with PyMuPDF and only pages without a usable text layer (scans, outlined text)
are sent to this runtime; images always are. Native pages and OCR lines are put
in reading order (columns) by `ocr_layout.py` and produce the same tagged blocks
`[pN:bNN|label=...]` for the LLM (one structured call, JSON schema imposed, one
retry on Pydantic validation failure).

When Gemini is configured, the backend reads image pages with Gemini vision first
(`backend/app/services/vision_ocr.py`, `OCR_VISION_ENABLED`): about 5 s per page
whatever the number of lines. **This runtime is then the fallback**, used when
Gemini fails (429, 5xx, timeout, empty result) or vision is disabled. It costs
0.5 to 1 s per line on CPU (133-line page: 68 s), so a dense CV can exceed the
120 s budget when the runtime is used alone.

Engines (`engine` in `runtime_config.yaml`, factory in `pipeline.py`):

| engine | output | measured, A4 CV page, i7-13620H |
|---|---|---|
| `pp-ocr` (default) | positioned `lines` + recognition confidence | 11-20 s/page on CPU (3 pages in parallel: ~30 s) |
| `vl-1.5` | native layout `blocks`, no confidence | 644 s/page on CPU, 56 s/page on RTX 5060 GPU |

PP-OCRv5 uses `PP-OCRv5_mobile_det` + `latin_PP-OCRv5_mobile_rec` (French
accents); document unwarping and text-line orientation are disabled (flat,
horizontal CV pages). oneDNN/MKLDNN stays disabled: with paddlepaddle 3.3.1 it
fails at run time on these models (`NotImplementedError ...
ConvertPirAttribute2RuntimeAttribute`). `page_workers` instances (loaded once
at startup) OCR the pages of one document in parallel; one document at a time.

POST /ocr returns pages with `lines` (pp-ocr) or `blocks` (vl-1.5), plus
`timings` (`render_ms`, `preprocess_ms`, `ocr_ms`). If the service is
unreachable or fails (5xx, invalid response), native PDF pages are still used
with a warning; document rejections (422) and busy/timeout responses keep
their specific API statuses and never fall back.

## Setup

Use a separate Python >= 3.10 environment. On Windows:

```powershell
.\setup.ps1 -Python python
.\start.ps1
.\warmup.ps1
```

An existing Python 3.9 environment must be replaced with a fresh environment.
Setup does not delete environments or model caches. Old downloaded Mobile
weights are unused; they may live in a shared PaddleX cache outside this repo.
The doc-parser extra is only needed by the optional VL-1.5 engine. Model
predownload and HTTP startup share the same pipeline factory (explicit model
names, never the library default). `start.ps1` uses `.venv` (CPU) unless
`runtime_config.yaml` sets `device: gpu:N`, in which case it requires `.venv-gpu`
(compatible GPU PaddlePaddle installation). For VL-1.5 on GPU, set
`engine: vl-1.5` and `device: gpu:0`.

Set OCR_SERVICE_URL=http://127.0.0.1:8080 in the backend environment.
Keep this service on a private network. Do not log uploaded CVs or model output.
To validate actual inference, run smoke_test.ps1 and the synthetic CV corpus
with RUN_PADDLEOCR_INTEGRATION=1. Unit tests do not establish model quality.

Official model/API: https://huggingface.co/PaddlePaddle/PaddleOCR-VL-1.5

## Validation on this workspace

The pinned Windows/Python 3.12 CPU environment installed successfully.
All VL-1.5 weights were downloaded and the factory loaded successfully.
A direct call to the runtime endpoint function on the synthetic CV returned
one page and four native blocks in approximately 104 seconds of inference.
This confirms inference on that fixture, not quality on all candidate CVs.
One initial Uvicorn launch exited during weight loading without a Python
traceback. The subsequent startup succeeded on port 18080: GET /health
reported pipeline v1.5 and POST /ocr returned one page and four blocks.
The temporary validation server was stopped after the test. A full corpus
benchmark remains necessary before claiming accuracy on all real CVs.
The targeted backend suite passed all 94 tests (contract, import, dates,
normalization, evidence mapping, multi-column geometry and error paths).

## Guardrails, authentication and observability

- **Per-page limits** (`runtime_config.yaml`): `max_page_pixels` (25 MP) and
  `max_page_dimension_px` (8000). PDF pages are rasterized at 200 DPI, reduced
  to fit; a page that cannot fit even at 72 DPI is rejected *before* any pixmap
  is allocated. Images are checked before decoding (EXIF orientation applied).
  `max_input_bytes` bounds the base64 payload before decoding. Keep these
  aligned with the backend (`OCR_MAX_PAGE_PIXELS`, `OCR_MAX_PAGE_DIMENSION_PX`,
  `MAX_IMPORT_FILE_SIZE_MB`).
- **422 rejections** carry `detail = {"reason", "message"}` with `reason` in
  `invalid_file_type`, `invalid_base64`, `unreadable`, `too_many_pages`,
  `page_too_large`; 413 uses `input_too_large`. The backend reads only `reason`.
- **Deadline**: the optional `deadlineSeconds` request field is checked between
  pages (504 `deadline_exceeded`). A running inference cannot be interrupted,
  so the overshoot is at most one page.
- **Authentication**: set `OCR_RUNTIME_TOKEN` in the runtime environment and
  `OCR_SHARED_SECRET` in the backend; the backend sends `X-OCR-Token`
  (`POST /ocr` only, `/health` stays public). `start.ps1` refuses to listen on a
  non-loopback address without `OCR_RUNTIME_TOKEN`.
- **Observability**: `GET /health` and `GET /ready` report `busy`, `maxPages`
  and `maxInputBytes`. The optional `X-Request-Id` header (32 hex) is echoed as
  `rid=` in log lines. Admin routes `GET /api/admin/ocr/metrics` and
  `/api/admin/ocr/health` expose backend-side counters and the runtime state.
- **Tests** (no model needed; pytest is not installed in this venv):
  `.venv\Scripts\python.exe -m unittest discover -s tests -v` from `ocr-runtime/`
  (or `-s ocr-runtime/tests` from the repository root).

Docker Compose currently runs only MongoDB. OCR stays a separate process;
no Docker GPU service is introduced into the existing database-only setup.
