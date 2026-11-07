"""Import d'un ancien CV (PDF/DOC/DOCX/PNG/JPG/JPEG) : extraction de texte puis structuration IA.

Le fichier n'est jamais conserve : le texte est extrait en memoire (y compris
via OCR pour les PDF scannes et les images) puis le contenu binaire est jete
(confidentialite). Seule exception technique : au-dela de 1 Mo, le serveur web
(Starlette) transite le corps de la requete par un fichier temporaire, supprime
en fin de requete. Si le service IA est indisponible, le texte brut
est tout de meme renvoye pour que le candidat puisse reprendre la main plutot
que de bloquer completement l'import.

Routage par format : DOCX (python-docx, zones de texte comprises) et DOC (piece
table, legacy_doc.py) sont lus nativement ; un PDF est analyse page par page
(PyMuPDF) et seules les pages sans couche texte exploitable (scans, texte
vectorise) partent a l'OCR ; les images, et un DOCX reduit a des images collees,
passent toujours par l'OCR. L'OCR est fait par la vision Gemini (vision_ocr.py),
avec le runtime PaddleOCR local en repli (`_recognize`). Les pages natives sont
remises dans l'ordre de lecture (colonnes) par ocr_layout et produisent les memes
blocs balises `[pN:bNN|label=...]` que l'OCR, pour que la validation de
provenance s'applique de la meme facon.
"""

import dataclasses
import io
import logging
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import date as _date
from enum import Enum
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from urllib.parse import urlparse

import fitz  # PyMuPDF
from docx import Document
from docx.oxml.ns import qn
from email_validator import EmailNotValidError, validate_email
from fastapi import UploadFile

from app.core.config import settings
from app.schemas.cv_import import (
    CvImportCertification,
    CvImportCustomSection,
    CvImportCustomSectionEntry,
    CvImportDraft,
    CvImportEducation,
    CvImportExperience,
    CvImportFieldEvidence,
    CvImportLanguage,
    CvImportOtherLink,
    CvImportPersonalInfo,
    CvImportProject,
    CvImportSkill,
)
from app.services import (
    cv_condense,
    cv_photo_extraction,
    legacy_doc,
    ocr_layout,
    ocr_service,
    pipeline_timing,
    vision_ocr,
)
from app.services.ai import service as ai_service

try:  # Dependance legere; un fallback conservateur garde les tests autonomes.
    import phonenumbers
except ImportError:  # pragma: no cover - exerce seulement avant installation de la dependance
    phonenumbers = None

logger = logging.getLogger("tunwork.cv_import")

DOCX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


class DocumentType(str, Enum):
    DOCX = "docx"
    DOC = "doc"
    PDF = "pdf"
    IMAGE = "image"


_EXTENSION_TYPES: Dict[str, DocumentType] = {
    ".pdf": DocumentType.PDF,
    ".docx": DocumentType.DOCX,
    ".doc": DocumentType.DOC,
    ".png": DocumentType.IMAGE,
    ".jpg": DocumentType.IMAGE,
    ".jpeg": DocumentType.IMAGE,
}

_CONTENT_TYPE_TYPES: Dict[str, DocumentType] = {
    "application/pdf": DocumentType.PDF,
    DOCX_CONTENT_TYPE: DocumentType.DOCX,
    "application/msword": DocumentType.DOC,
    "image/png": DocumentType.IMAGE,
    "image/jpeg": DocumentType.IMAGE,
    "image/jpg": DocumentType.IMAGE,
}

# Signatures binaires ("magic bytes") attendue pour chaque type de document : un
# fichier ne doit pas etre reconnu sur la seule foi de son extension ou du
# Content-Type declare par le client (tous deux facilement usurpables), par
# exemple un executable renomme en `.pdf`.
_SIGNATURES: Dict[DocumentType, tuple] = {
    DocumentType.PDF: (b"%PDF",),
    DocumentType.DOCX: (b"PK\x03\x04",),  # .docx est une archive ZIP (OOXML)
    DocumentType.DOC: (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),  # conteneur OLE2 (Word 97-2003)
    DocumentType.IMAGE: (b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff"),  # PNG, JPEG
}

# --- Routage des pages PDF ---------------------------------------------------
# Une page part a l'OCR si sa couche texte est absente ou inexploitable :
# moins de _NATIVE_MIN_ALNUM caracteres alphanumeriques (scan, texte vectorise
# en contours), plus de _NATIVE_MAX_GARBAGE_RATIO de caracteres illisibles
# (police sans table Unicode), ou une grande image (scan) accompagnee de peu de
# texte (en-tete natif + corps scanne). Une page blanche part aussi a l'OCR :
# rare, et preferable a la perte silencieuse d'un contenu dessine.
_NATIVE_MIN_ALNUM = 30
_NATIVE_MAX_GARBAGE_RATIO = 0.10
_SCAN_IMAGE_COVERAGE = 0.5
_NATIVE_MIN_ALNUM_WITH_SCAN = 200
# ocr_layout raisonne en pixels a ~200 DPI (seuils de fosse de colonnes) : les
# coordonnees PDF (points, 72/pouce) y sont converties puis reconverties.
_LAYOUT_SCALE = 200 / 72

# --- DOCX ---------------------------------------------------------------------
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
# Une image plus petite (logo, photo d'identite) ne contient pas le texte du CV.
_DOCX_PAGE_IMAGE_MIN_PX = 800
_DOCX_PAGE_IMAGE_FORMATS = {"PNG", "JPEG", "GIF", "BMP", "TIFF"}  # EMF/WMF : non lisibles par PyMuPDF
_A4_WIDTH_PT = 595.0

# --- Garde-fous images et PDF ------------------------------------------------
# Une image < 10 Mo compressee peut representer des dizaines de megapixels
# decompresses (bombe de decompression) et faire exploser le runtime OCR
# (rasterisation + base64). Un PDF de quelques Ko peut de meme declarer une
# page geante. On rejette avant tout envoi reseau, avec les plafonds
# OCR_MAX_PAGE_PIXELS / OCR_MAX_PAGE_DIMENSION_PX (memes valeurs que le runtime).
# Pour un PDF, la page est rasterisee a 72 DPI au minimum : c'est cette taille
# (1 point = 1 pixel) qui doit tenir dans les plafonds.


class CvImportError(Exception):
    """Erreur metier liee a l'import d'un CV."""


class UnsupportedFileTypeError(CvImportError):
    """Le type de fichier n'est pas pris en charge, ou son contenu ne correspond pas au type declare."""


class LegacyDocFormatError(CvImportError):
    """Fichier .doc (Word 97-2003) illisible : chiffre, anterieur a Word 97 ou corrompu.

    Les .doc Word 97-2003 standards sont lus via leur piece table (voir
    legacy_doc.py), jamais par un balayage approximatif du binaire. Seuls les
    cas hors de cette structure aboutissent ici, avec un message invitant a
    convertir le fichier.
    """


class FileTooLargeError(CvImportError):
    """Le fichier depasse la taille maximale autorisee."""

    def __init__(self, size_bytes: int):
        self.size_bytes = size_bytes
        super().__init__(f"Fichier trop volumineux : {size_bytes} octets.")


class EmptyExtractionError(CvImportError):
    """Aucun texte n'a pu etre extrait du fichier (fichier vide ou reellement sans contenu textuel)."""


class CorruptedFileError(CvImportError):
    """Le fichier est illisible (PDF/DOCX/image corrompu ou malforme)."""


class OcrUnavailableError(CvImportError):
    """Le service OCR est indisponible ou a refuse le document."""


class OcrBusyError(OcrUnavailableError):
    """Le service OCR traite deja le nombre maximal de documents."""


class OcrTimeoutError(CvImportError):
    """Le delai maximal du service OCR a ete depasse."""


class DocumentTooLargeError(CvImportError):
    """Une page depasse le plafond de pixels/dimensions de l'OCR (page geante)."""


class TooManyPagesError(CvImportError):
    """Le document depasse le nombre maximal de pages OCR."""

    def __init__(self, page_count: int):
        self.page_count = page_count
        super().__init__(f"Document trop long : {page_count} pages.")


@dataclass(frozen=True)
class ExtractedDocument:
    """Resultat riche de l'extraction, avec projection texte retrocompatible."""

    raw_text: str
    ocr_document: Optional[ocr_service.OcrDocument] = None
    warnings: Tuple[str, ...] = ()
    # Photo d'identite trouvee dans le document (JPEG), voir cv_photo_extraction.py.
    photo_jpeg: Optional[bytes] = None


def detect_document_type(upload: UploadFile) -> DocumentType:
    """Determine le type de document a partir du Content-Type puis, a defaut, de l'extension.

    Rejette tout fichier dont ni l'un ni l'autre ne correspond a un format
    accepte (PDF, DOC, DOCX, PNG, JPG, JPEG).
    """
    content_type = (upload.content_type or "").lower().split(";")[0].strip()
    filename = (upload.filename or "").lower()
    extension = Path(filename).suffix

    doc_type = _CONTENT_TYPE_TYPES.get(content_type)
    if doc_type is None:
        doc_type = _EXTENSION_TYPES.get(extension)
    if doc_type is None:
        raise UnsupportedFileTypeError(content_type or extension)
    return doc_type


def _verify_signature(doc_type: DocumentType, content: bytes) -> None:
    """Verifie que le contenu reel du fichier correspond au type annonce (extension/MIME)."""
    signatures = _SIGNATURES[doc_type]
    if not any(content.startswith(signature) for signature in signatures):
        raise UnsupportedFileTypeError(doc_type.value)


def _page_fits_ocr_limits(width: float, height: float) -> bool:
    """Vrai si une page `width` x `height` (pixels ou points a 72 DPI) respecte les plafonds OCR."""
    if not (width > 0 and height > 0):
        return False
    return (
        width * height <= settings.OCR_MAX_PAGE_PIXELS
        and max(width, height) <= settings.OCR_MAX_PAGE_DIMENSION_PX
    )


def _check_pdf_page_geometry(document: "fitz.Document") -> None:
    """Rejette un PDF dont une page declare une taille deraisonnable (avant tout envoi au runtime)."""
    for page in document:
        if not _page_fits_ocr_limits(page.rect.width, page.rect.height):
            logger.warning("cv_import pdf_rejected reason=page_too_large")
            raise DocumentTooLargeError()


def _native_lines(page: "fitz.Page") -> List[ocr_layout.OcrLine]:
    """Lignes de la couche texte, en coordonnees ~200 DPI pour ocr_layout."""
    lines: List[ocr_layout.OcrLine] = []
    try:
        blocks = page.get_text("dict")["blocks"]
    except Exception:  # pragma: no cover - couches texte PDF tres variees
        return lines
    for block in blocks:
        for line in block.get("lines", []):
            text = "".join(span.get("text", "") for span in line.get("spans", [])).strip()
            if not text:
                continue
            x0, y0, x1, y1 = (value * _LAYOUT_SCALE for value in line["bbox"])
            lines.append(ocr_layout.OcrLine(text=text, confidence=None, bbox=(x0, y0, x1, y1)))
    return lines


def _page_needs_ocr(page: "fitz.Page", lines: Sequence[ocr_layout.OcrLine]) -> bool:
    text = "".join(line.text for line in lines)
    alnum = sum(char.isalnum() for char in text)
    if alnum < _NATIVE_MIN_ALNUM:
        return True
    garbage = sum(char == "�" or 0xE000 <= ord(char) <= 0xF8FF for char in text)
    if garbage > _NATIVE_MAX_GARBAGE_RATIO * len(text):
        return True
    page_area = page.rect.width * page.rect.height
    try:
        image_area = sum(fitz.Rect(info["bbox"]).intersect(page.rect).get_area() for info in page.get_image_info())
    except Exception:  # pragma: no cover
        image_area = 0.0
    return page_area > 0 and image_area / page_area >= _SCAN_IMAGE_COVERAGE and alnum < _NATIVE_MIN_ALNUM_WITH_SCAN


def _native_page(page_number: int, lines: Sequence[ocr_layout.OcrLine], width_pt: float) -> ocr_service.OcrPage:
    """Page native remise dans l'ordre de lecture (colonnes) comme une page OCR."""
    layout_blocks = ocr_layout.reconstruct_blocks(lines, width_pt * _LAYOUT_SCALE)
    blocks = tuple(
        ocr_service.OcrBlock(
            block_id=f"p{page_number}:b{ordinal:02d}",
            order=ordinal,
            label="heading" if layout_block.is_heading else "text",
            text=layout_block.text,
            bbox=tuple(round(value / _LAYOUT_SCALE, 1) for value in layout_block.bbox),
            coordinate_space="pdf_points",
        )
        for ordinal, layout_block in enumerate(layout_blocks, start=1)
    )
    return ocr_service.OcrPage(page_number=page_number, blocks=blocks)


def _renumber_ocr_pages(
    ocr_document: ocr_service.OcrDocument, original_numbers: Sequence[int]
) -> List[ocr_service.OcrPage]:
    """Rend aux pages OCR (envoyees seules, numerotees 1..k) leur numero d'origine."""
    pages = []
    for page in ocr_document.pages:
        if not 1 <= page.page_number <= len(original_numbers):
            continue
        number = original_numbers[page.page_number - 1]
        blocks = tuple(
            dataclasses.replace(block, block_id=f"p{number}:b{block.order:02d}") for block in page.blocks
        )
        pages.append(dataclasses.replace(page, page_number=number, blocks=blocks))
    return pages


def _pdf_subset(document: "fitz.Document", page_indexes: Sequence[int]) -> bytes:
    subset = fitz.open()
    try:
        for index in page_indexes:
            subset.insert_pdf(document, from_page=index, to_page=index)
        return subset.tobytes(garbage=1, deflate=True)
    finally:
        subset.close()


def _recognize(content: bytes, file_type: str) -> ocr_service.OcrDocument:
    """OCR des pages image : vision Gemini d'abord, runtime PaddleOCR local en repli."""
    if vision_ocr.is_enabled():
        try:
            return vision_ocr.extract_document(content, file_type)
        except vision_ocr.VisionOcrError as exc:
            logger.warning(
                "cv_import strategy=vision_fallback reason=%s rid=%s", exc, ocr_service.current_request_id()
            )
    return ocr_service.extract_document(content, file_type)


def _extract_pdf_document(content: bytes) -> ExtractedDocument:
    """Texte natif pour les pages qui en ont un, OCR uniquement pour les autres."""

    with pipeline_timing.stage("router"):
        try:
            document = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:  # depend de la variete des PDF malformes
            raise CorruptedFileError() from exc
    with document:
        page_count = document.page_count
        if page_count == 0:
            raise CorruptedFileError()
        # Nombre de pages d'abord (peu couteux), puis geometrie de chaque page.
        if page_count > settings.OCR_MAX_PAGES:
            raise TooManyPagesError(page_count)
        _check_pdf_page_geometry(document)

        native_pages: List[ocr_service.OcrPage] = []
        ocr_indexes: List[int] = []
        with pipeline_timing.stage("native_text"):
            for index, page in enumerate(document):
                lines = _native_lines(page)
                if _page_needs_ocr(page, lines):
                    ocr_indexes.append(index)
                else:
                    native_pages.append(_native_page(index + 1, lines, page.rect.width))
        logger.info(
            "cv_import strategy=pdf_routed pages=%d native=%d ocr=%d rid=%s",
            page_count, len(native_pages), len(ocr_indexes), ocr_service.current_request_id(),
        )
        if not ocr_indexes:
            return _pdf_result(native_pages, [], engine="PyMuPDF")

        ocr_content = content if len(ocr_indexes) == page_count else _pdf_subset(document, ocr_indexes)

    t0 = time.monotonic()
    try:
        with ocr_service.expected_pages(len(ocr_indexes)):
            ocr_document = _recognize(ocr_content, "pdf")
    except (ocr_service.OCRBusyError, ocr_service.OCRTimeoutError):
        # Saturation et timeout ont des statuts HTTP dedies (503/504). Les
        # masquer par un repli natif rendrait ces garanties dependantes de la
        # presence accidentelle de pages natives dans le PDF.
        raise
    except (ocr_service.OCRUnavailableError, ocr_service.OCRExecutionError):
        # Panne d'infrastructure ou erreur du moteur : les pages natives restent
        # exploitables. Un refus du document (`OCRRejectedError`) ne declenche pas ce repli.
        if not native_pages:
            raise
        logger.warning("cv_import strategy=pdf_native_fallback reason=ocr_failed ocr_pages=%d", len(ocr_indexes))
        return _pdf_result(native_pages, [], engine="PyMuPDF", warnings=(
            "Le service OCR était indisponible : seule la couche texte du PDF a été utilisée "
            "({0} page(s) sans texte n'ont pas pu être lues).".format(len(ocr_indexes)),
        ))

    logger.info(
        "cv_import ocr_done pages=%d ocr_ms=%d rid=%s",
        len(ocr_document.pages),
        int((time.monotonic() - t0) * 1000),
        ocr_service.current_request_id(),
    )
    with pipeline_timing.stage("normalize"):
        ocr_pages = _renumber_ocr_pages(ocr_document, [index + 1 for index in ocr_indexes])
        engine = ocr_document.engine if not native_pages else f"{ocr_document.engine}+PyMuPDF"
        return _pdf_result(native_pages, ocr_pages, engine=engine, version=ocr_document.version)


def _pdf_result(
    native_pages: Sequence[ocr_service.OcrPage],
    ocr_pages: Sequence[ocr_service.OcrPage],
    *,
    engine: str,
    version: str = fitz.VersionBind,
    warnings: Tuple[str, ...] = (),
) -> ExtractedDocument:
    pages = tuple(sorted([*native_pages, *ocr_pages], key=lambda page: page.page_number))
    raw_text = ocr_service.document_markdown(pages)
    if not raw_text:
        return ExtractedDocument(raw_text="", warnings=warnings)
    document = ocr_service.OcrDocument(engine=engine, version=version, raw_text=raw_text, pages=pages)
    return ExtractedDocument(raw_text=raw_text, ocr_document=document, warnings=warnings)


def _iter_block_text(container) -> "list":
    """Texte de tous les paragraphes d'un conteneur, tableaux imbriques compris.

    `python-docx` n'expose que les paragraphes de premier niveau via
    `document.paragraphs` : le contenu des tableaux en est absent. Or la
    majorite des modeles de CV Word sont mis en page dans des tableaux, ce qui
    donnait un texte vide sur des fichiers pourtant parfaitement lisibles.
    """
    parts = []
    for paragraph in getattr(container, "paragraphs", []):
        if paragraph.text.strip():
            parts.append(paragraph.text)
    for table in getattr(container, "tables", []):
        for row in table.rows:
            for cell in row.cells:
                parts.extend(_iter_block_text(cell))
    return parts


def _textbox_text(element) -> "list":
    """Texte des zones de texte, absentes de `paragraphs` : nombreux modeles de CV Word.

    Word enregistre chaque zone deux fois (DrawingML puis repli VML dans
    `mc:Fallback`) : le repli est ignore pour ne pas dupliquer le texte.
    """
    parts = []
    for box in element.iter(qn("w:txbxContent")):
        if any(ancestor.tag == _MC_FALLBACK for ancestor in box.iterancestors()):
            continue
        for paragraph in box.iter(qn("w:p")):
            text = "".join(node.text or "" for node in paragraph.iter(qn("w:t")))
            if text.strip():
                parts.append(text)
    return parts


def _extract_docx_text(content: bytes) -> str:
    try:
        document = Document(io.BytesIO(content))
        parts = _iter_block_text(document)
        parts.extend(_textbox_text(document.element))
        # En-tetes/pieds de page : certains CV y placent les coordonnees.
        for section in document.sections:
            parts.extend(_iter_block_text(section.header))
            parts.extend(_textbox_text(section.header._element))
            parts.extend(_iter_block_text(section.footer))
            parts.extend(_textbox_text(section.footer._element))
    except Exception as exc:  # pragma: no cover - depend de la variete des DOCX malformes
        raise CorruptedFileError() from exc

    # Les cellules fusionnees sont renvoyees une fois par colonne couverte :
    # on retire les repetitions consecutives pour ne pas polluer le prompt.
    deduped = [part for index, part in enumerate(parts) if index == 0 or part != parts[index - 1]]
    logger.info("cv_import strategy=docx_native")
    return "\n".join(deduped).strip()


def _docx_images_as_pdf(content: bytes) -> Optional[bytes]:
    """PDF d'une page par grande image du DOCX (logos et petites photos exclus), ou None."""
    from PIL import Image

    output = fitz.open()
    try:
        document = Document(io.BytesIO(content))
        for part in document.part.related_parts.values():
            if not str(getattr(part, "content_type", "")).startswith("image/"):
                continue
            if output.page_count >= settings.OCR_MAX_PAGES:
                break
            try:
                with Image.open(io.BytesIO(part.blob)) as image:
                    width, height, image_format = image.width, image.height, image.format
            except Exception:  # image illisible : ignoree
                continue
            if image_format in _DOCX_PAGE_IMAGE_FORMATS and max(width, height) >= _DOCX_PAGE_IMAGE_MIN_PX:
                page = output.new_page(width=_A4_WIDTH_PT, height=_A4_WIDTH_PT * height / width)
                page.insert_image(page.rect, stream=part.blob)
        return output.tobytes() if output.page_count else None
    finally:
        output.close()


def _extract_docx_document(content: bytes) -> ExtractedDocument:
    """Texte natif ; OCR des images seulement si le DOCX n'est qu'un scan ou une maquette collee."""
    with pipeline_timing.stage("native_text"):
        text = _extract_docx_text(content)
        images_pdf = None if sum(char.isalnum() for char in text) >= _NATIVE_MIN_ALNUM else _docx_images_as_pdf(content)
    if images_pdf is None:
        return ExtractedDocument(raw_text=text)
    logger.info("cv_import strategy=docx_images_ocr")
    document = _recognize(images_pdf, "pdf")
    return ExtractedDocument(raw_text=document.raw_text, ocr_document=document)


def _extract_doc_text(content: bytes) -> str:
    try:
        text = legacy_doc.extract_text(content)
    except legacy_doc.LegacyDocError as exc:
        # Raison technique seulement (jamais de contenu) : chiffre, Word 6/95, OLE corrompu.
        logger.warning("cv_import doc_unreadable reason=%s", exc)
        raise LegacyDocFormatError() from exc
    logger.info("cv_import strategy=doc_native")
    return text


def _extract_image_document(content: bytes) -> ExtractedDocument:
    with pipeline_timing.stage("router"):
        _check_image(content)
    logger.info("cv_import strategy=image_ocr")
    t0 = time.monotonic()
    document = _recognize(content, "image")
    logger.info(
        "cv_import ocr_done pages=%d ocr_ms=%d rid=%s",
        len(document.pages),
        int((time.monotonic() - t0) * 1000),
        ocr_service.current_request_id(),
    )
    return ExtractedDocument(raw_text=document.raw_text, ocr_document=document)


def _check_image(content: bytes) -> None:
    from PIL import Image

    try:
        with Image.open(io.BytesIO(content)) as image:
            width, height = image.size
            if not _page_fits_ocr_limits(width, height):
                logger.warning(
                    "cv_import image_rejected reason=too_many_pixels width=%d height=%d",
                    width,
                    height,
                )
                raise CorruptedFileError()
            # `verify()` detecte les donnees tronquees/corrompues sans decoder
            # tous les pixels. Apres `verify()`, l'objet n'est plus utilisable
            # mais la taille lue ci-dessus suffit (le decodage complet est
            # refait par le runtime OCR).
            image.verify()
    except CorruptedFileError:
        raise
    except Exception as exc:
        # Inclut UnidentifiedImageError, OSError, ValueError et
        # DecompressionBombError (qui n'herite pas d'OSError) : tout echec
        # de lecture d'image devient un 422 controle, jamais un 500.
        raise CorruptedFileError() from exc


def validate_upload(upload: UploadFile, content: bytes) -> DocumentType:
    """Controles rapides (taille, type, signature), sans extraction : 4xx immediat possible."""

    max_bytes = settings.MAX_IMPORT_FILE_SIZE_MB * 1024 * 1024
    size = len(content)
    logger.info("cv_import request content_type=%r size_bytes=%d rid=%s", upload.content_type, size, ocr_service.current_request_id())

    if size > max_bytes:
        raise FileTooLargeError(size)

    doc_type = detect_document_type(upload)

    if not content:
        raise EmptyExtractionError()

    _verify_signature(doc_type, content)
    return doc_type


def extract_document(upload: UploadFile, content: bytes) -> ExtractedDocument:
    """Valide le fichier et retourne le texte ainsi que le layout OCR eventuel."""

    with pipeline_timing.stage("router"):
        doc_type = validate_upload(upload, content)
    size = len(content)

    t0 = time.monotonic()
    try:
        if doc_type is DocumentType.DOCX:
            extracted = _extract_docx_document(content)
        elif doc_type is DocumentType.DOC:
            with pipeline_timing.stage("native_text"):
                extracted = ExtractedDocument(raw_text=_extract_doc_text(content))
        elif doc_type is DocumentType.IMAGE:
            extracted = _extract_image_document(content)
        else:
            extracted = _extract_pdf_document(content)
    except ocr_service.OCRBusyError as exc:
        logger.warning("cv_import ocr_failed kind=busy rid=%s", ocr_service.current_request_id())
        raise OcrBusyError() from exc
    except ocr_service.OCRTimeoutError as exc:
        logger.warning("cv_import ocr_failed kind=timeout rid=%s", ocr_service.current_request_id())
        raise OcrTimeoutError() from exc
    except ocr_service.OCRRejectedError as exc:
        # Refus du runtime = probleme de document (pas d'infrastructure) : on
        # restitue la cause reelle plutot qu'un 503 « OCR a echoue ».
        logger.warning(
            "cv_import ocr_failed kind=rejected reason=%s rid=%s", exc.reason, ocr_service.current_request_id()
        )
        if exc.reason == "too_many_pages":
            raise TooManyPagesError(0) from exc
        if exc.reason == "page_too_large":
            raise DocumentTooLargeError() from exc
        if exc.reason == "input_too_large":
            raise FileTooLargeError(size) from exc
        if exc.reason in {"unreadable", "invalid_base64", "invalid_file_type"}:
            raise CorruptedFileError() from exc
        raise OcrUnavailableError() from exc
    except ocr_service.OCRError as exc:
        logger.warning("cv_import ocr_failed kind=unavailable rid=%s", ocr_service.current_request_id())
        raise OcrUnavailableError() from exc
    elapsed_ms = int((time.monotonic() - t0) * 1000)

    if not extracted.raw_text:
        logger.info("cv_import extraction_empty total_ms=%d", elapsed_ms)
        raise EmptyExtractionError()

    logger.info(
        "cv_import extraction_done total_ms=%d text_len=%d rid=%s",
        elapsed_ms,
        len(extracted.raw_text),
        ocr_service.current_request_id(),
    )
    with pipeline_timing.stage("photo"):
        photo = cv_photo_extraction.extract(doc_type.value, content, extracted.ocr_document)
    return dataclasses.replace(extracted, photo_jpeg=photo)


def extract_text(upload: UploadFile, content: bytes) -> str:
    """Projection texte retrocompatible du resultat d'extraction riche."""

    return extract_document(upload, content).raw_text


_DATE_DAY_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATE_MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
_DATE_YEAR_RE = re.compile(r"^\d{4}$")
_DATE_PRECISIONS = {"day", "month", "year"}
_CONTRACT_TYPES = {"cdi", "cdd", "stage", "alternance", "freelance", "interim", "benevolat", "autre"}
_TARGET_EXPERIENCE_LEVELS = {"etudiant", "junior", "confirme", "senior", "manager"}


def _enum_key(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    ascii_value = unicodedata.normalize("NFKD", value.strip()).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", ascii_value.casefold()).strip("_")


def _strings(value: Any) -> List[str]:
    if not isinstance(value, list):
        return []
    return [item.strip() for item in value if isinstance(item, str) and item.strip()]


_MONTH_NUMBERS = {
    "janvier": 1, "january": 1, "jan": 1, "fevrier": 2, "february": 2, "feb": 2,
    "mars": 3, "march": 3, "mar": 3, "avril": 4, "april": 4, "apr": 4,
    "mai": 5, "may": 5, "juin": 6, "june": 6, "jun": 6,
    "juillet": 7, "july": 7, "jul": 7, "aout": 8, "august": 8, "aug": 8,
    "septembre": 9, "september": 9, "sept": 9, "sep": 9,
    "octobre": 10, "october": 10, "oct": 10, "novembre": 11,
    "november": 11, "nov": 11, "decembre": 12, "december": 12, "dec": 12,
}


def _normalize_partial_date(value: Any, declared_precision: Any = None) -> Tuple[Optional[str], Optional[str]]:
    """Normalise une date partielle sans perdre l'information de precision.

    La valeur technique persistee est une date ISO complete, tandis que la
    precision empeche l'interface d'afficher un jour/mois absent de la source.
    """
    if not isinstance(value, str) or not value.strip():
        return None, None
    cleaned = value.strip()
    # Accept explicit French/English month names and common numeric formats.
    month_names = _MONTH_NUMBERS
    folded = unicodedata.normalize("NFKD", cleaned).encode("ascii", "ignore").decode().lower()
    folded = re.sub(r"^(?:depuis|since)\s+", "", folded)
    named = re.fullmatch(r"([a-z]+)\.?\s+(\d{4})", folded)
    numeric = re.fullmatch(r"(\d{1,2})/(\d{4})", folded)
    if named and named[1] in month_names:
        cleaned = f"{named[2]}-{month_names[named[1]]:02d}"
    elif numeric:
        cleaned = f"{numeric[2]}-{int(numeric[1]):02d}"
    elif _DATE_YEAR_RE.fullmatch(folded):
        cleaned = folded
    precision = declared_precision if declared_precision in _DATE_PRECISIONS else None
    if _DATE_DAY_RE.match(cleaned):
        normalized, inferred = cleaned, "day"
    elif _DATE_MONTH_RE.match(cleaned):
        normalized, inferred = f"{cleaned}-01", "month"
    elif _DATE_YEAR_RE.match(cleaned):
        normalized, inferred = f"{cleaned}-01-01", "year"
    else:
        return None, None
    try:
        year, month, day = (int(part) for part in normalized.split("-"))
        _date(year, month, day)
    except ValueError:
        return None, None
    # Une precision declaree ne peut pas etre plus fine que la valeur source.
    rank = {"year": 0, "month": 1, "day": 2}
    if precision is None or rank[precision] > rank[inferred]:
        precision = inferred
    return normalized, precision


def _experiences_from(structured: Dict[str, Any]) -> list:
    rows = []
    for exp in structured.get("experiences") or []:
        # Les endpoints persistants exigent ces deux champs. Une ligne partielle
        # est donc signalee puis ignoree dans build_draft, jamais envoyee vers un
        # PUT qui echouerait tardivement en 422.
        if not isinstance(exp, dict) or not exp.get("job_title") or not exp.get("company"):
            continue
        start_date, start_precision = _normalize_partial_date(
            exp.get("start_date"), exp.get("start_date_precision")
        )
        end_date, end_precision = _normalize_partial_date(
            exp.get("end_date"), exp.get("end_date_precision")
        )
        is_current = bool(exp.get("is_current"))
        if is_current:
            end_date, end_precision = None, None
        elif start_date and end_date and end_date < start_date:
            end_date, end_precision = None, None
        contract_type = _enum_key(exp.get("contract_type"))
        if contract_type not in _CONTRACT_TYPES:
            contract_type = None
        # Passe SEMANTIQUE avant toute optimisation de rendu : un CV importe
        # redit tres souvent en puces ce que sa description raconte deja en
        # paragraphe. Retirer cette redondance libere de la hauteur sans rien
        # perdre d'informatif - donc avant de resserrer un espacement ou de
        # reduire une police cote rendu (voir cv_condense.py).
        description, (missions, achievements) = cv_condense.condense_entry(
            exp.get("description") or "",
            _strings(exp.get("missions")),
            _strings(exp.get("achievements")),
        )
        rows.append(
            CvImportExperience(
                job_title=str(exp.get("job_title")).strip(),
                company=str(exp.get("company")).strip(),
                city=exp.get("city"),
                country=exp.get("country"),
                contract_type=contract_type,
                start_date=start_date,
                start_date_precision=start_precision,
                end_date=end_date,
                end_date_precision=end_precision,
                is_current=is_current,
                duration_months=_duration_months(start_date, start_precision, end_date, end_precision, is_current),
                description=description or None,
                missions=missions,
                achievements=achievements,
                technologies=_strings(exp.get("technologies")),
            )
        )
    return rows


def _education_from(structured: Dict[str, Any]) -> list:
    rows = []
    for edu in structured.get("education") or []:
        if not isinstance(edu, dict) or not edu.get("degree") or not edu.get("institution"):
            continue
        start_date, start_precision = _normalize_partial_date(
            edu.get("start_date"), edu.get("start_date_precision")
        )
        end_date, end_precision = _normalize_partial_date(
            edu.get("end_date"), edu.get("end_date_precision")
        )
        is_current = bool(edu.get("is_current"))
        if is_current:
            end_date, end_precision = None, None
        elif start_date and end_date and end_date < start_date:
            end_date, end_precision = None, None
        rows.append(
            CvImportEducation(
                degree=str(edu.get("degree")).strip(),
                institution=str(edu.get("institution")).strip(),
                field_of_study=edu.get("field_of_study"),
                city=edu.get("city"),
                country=edu.get("country"),
                start_date=start_date,
                start_date_precision=start_precision,
                end_date=end_date,
                end_date_precision=end_precision,
                is_current=is_current,
                description=edu.get("description"),
                honors=edu.get("honors"),
                projects=_strings(edu.get("projects")),
            )
        )
    return rows


_SKILL_CATEGORIES = {
    "technique", "metier", "management", "outils", "soft_skills", "langage", "framework",
    "bibliotheque", "base_de_donnees", "cloud", "devops", "outil", "methodologie", "systeme",
    "fonctionnel", "soft_skill", "autre",
}
_SKILL_LEVELS = {"debutant", "intermediaire", "avance", "expert"}


def _skills_from(structured: Dict[str, Any]) -> Tuple[List[str], List[CvImportSkill]]:
    legacy = _strings(structured.get("skills"))
    details: List[CvImportSkill] = []
    for skill in structured.get("skill_details") or []:
        if not isinstance(skill, dict) or not skill.get("name"):
            continue
        category = _enum_key(skill.get("category"))
        if category not in _SKILL_CATEGORIES:
            category = "autre"
        level_key = _enum_key(skill.get("level"))
        level = level_key if level_key in _SKILL_LEVELS else None
        years = _bounded_int(skill.get("years_experience"), 0, 60)
        details.append(
            CvImportSkill(
                name=str(skill.get("name")).strip(),
                category=category,
                level=level,
                years_experience=years,
            )
        )
    if details:
        known = {item.casefold() for item in legacy}
        legacy.extend(item.name for item in details if item.name.casefold() not in known)
    elif legacy:
        details = [CvImportSkill(name=item, category="autre") for item in legacy]
    return legacy, details


_LANGUAGE_LEVELS = {
    "debutant", "intermediaire", "professionnel", "courant", "bilingue", "maternelle",
    "A1", "A2", "B1", "B2", "C1", "C2",
}


def _languages_from(structured: Dict[str, Any]) -> list:
    rows = []
    for lang in structured.get("languages") or []:
        if not isinstance(lang, dict) or not lang.get("name"):
            continue
        level = lang.get("level")
        if isinstance(level, str):
            key = _enum_key(level)
            aliases = {
                "native": "maternelle",
                "langue_maternelle": "maternelle",
                "fluent": "courant",
                "debutant": "debutant",
                "intermediaire": "intermediaire",
                "professionnel": "professionnel",
                "courant": "courant",
                "bilingue": "bilingue",
                "maternelle": "maternelle",
            }
            upper = level.strip().upper()
            level = upper if upper in _LANGUAGE_LEVELS else aliases.get(key)
        if level not in _LANGUAGE_LEVELS:
            level = None
        scale = "cecrl" if level in {"A1", "A2", "B1", "B2", "C1", "C2"} else "descriptive"
        rows.append(CvImportLanguage(name=str(lang.get("name")).strip(), level_scale=scale, level=level))
    return rows


def _certifications_from(structured: Dict[str, Any], warnings: List[str]) -> list:
    rows = []
    for cert in structured.get("certifications") or []:
        if not isinstance(cert, dict) or not cert.get("name"):
            continue
        issue_date, issue_precision = _normalize_partial_date(
            cert.get("issue_date"), cert.get("issue_date_precision")
        )
        expiry_date, expiry_precision = _normalize_partial_date(
            cert.get("expiry_date"), cert.get("expiry_date_precision")
        )
        if issue_date and expiry_date and expiry_date < issue_date:
            expiry_date, expiry_precision = None, None
        url = _clean_generic_url(cert.get("url"), "Le lien de certification", warnings)
        rows.append(
            CvImportCertification(
                name=str(cert.get("name")).strip(),
                issuer=cert.get("issuer"),
                issue_date=issue_date,
                issue_date_precision=issue_precision,
                expiry_date=expiry_date,
                expiry_date_precision=expiry_precision,
                credential_id=cert.get("credential_id"),
                url=url,
            )
        )
    return rows


def _projects_from(structured: Dict[str, Any], warnings: List[str]) -> list:
    rows = []
    for project in structured.get("projects") or []:
        if not isinstance(project, dict) or not project.get("name"):
            continue
        start_date, start_precision = _normalize_partial_date(
            project.get("start_date"), project.get("start_date_precision")
        )
        end_date, end_precision = _normalize_partial_date(
            project.get("end_date"), project.get("end_date_precision")
        )
        if start_date and end_date and end_date < start_date:
            end_date, end_precision = None, None
        # Meme passe semantique que pour les experiences (voir
        # `_experiences_from`) : la description d'un projet reprend souvent
        # mot pour mot ses realisations listees juste en dessous.
        description, (achievements,) = cv_condense.condense_entry(
            project.get("description") or "", _strings(project.get("achievements"))
        )
        rows.append(
            CvImportProject(
                name=str(project.get("name")).strip(),
                role=project.get("role"),
                description=description or None,
                technologies=_strings(project.get("technologies")),
                url=_clean_generic_url(project.get("url"), "Le lien du projet", warnings),
                repository_url=_clean_generic_url(
                    project.get("repository_url"), "Le dépôt du projet", warnings
                ),
                start_date=start_date,
                start_date_precision=start_precision,
                end_date=end_date,
                end_date_precision=end_precision,
                achievements=achievements,
            )
        )
    return rows


# --- Validation defensive des champs personnels critiques ------------------
#
# L'IA est deja instruite (voir prompts.parse_cv_system_prompt) de ne renvoyer
# ces champs qu'avec confiance, mais un modele de langage reste faillible et
# peut se dire confiant a tort. Cote code, on revalide donc le FORMAT de
# chaque champ critique independamment de ce que l'IA affirme (une URL
# github_url qui pointe vers linkedin.com est rejetee meme si le modele l'a
# donnee), puis on applique en plus le score `field_confidence` qu'elle a
# fourni. Un champ qui echoue l'une ou l'autre verification est mis a null
# plutot que transmis tel quel : conforme au principe "precision > quantite".

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

LOW_CONFIDENCE_THRESHOLD = 0.6
UNCERTAIN_CONFIDENCE_THRESHOLD = 0.8

_FIELD_LABELS = {
    "email": "L'adresse e-mail détectée",
    "phone": "Le numéro de téléphone détecté",
    "birth_date": "La date de naissance détectée",
    "address": "L'adresse postale détectée",
    "github_url": "Le lien GitHub détecté",
    "linkedin_url": "Le lien LinkedIn détecté",
}


def _bounded_int(value: Any, minimum: int, maximum: int) -> Optional[int]:
    if isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if minimum <= parsed <= maximum else None


def _clean_email(value: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not value or not value.strip():
        return None, None
    raw = value.strip()
    try:
        result = validate_email(raw, check_deliverability=False)
    except EmailNotValidError:
        # Corrections OCR volontairement tres bornees. On ne retient une
        # variante que si elle est la seule a produire une adresse valide.
        candidates = {re.sub(r"\s+", "", raw)}
        if raw.count("@") == 1:
            local, domain = raw.split("@", 1)
            candidates.add(f"{local.strip()}@{domain.strip().replace(',', '.')}")
        valid_candidates: Set[str] = set()
        for candidate in candidates:
            if candidate == raw:
                continue
            try:
                valid_candidates.add(
                    validate_email(candidate, check_deliverability=False).normalized
                )
            except EmailNotValidError:
                continue
        if len(valid_candidates) == 1:
            corrected = next(iter(valid_candidates))
            return corrected, "L'adresse e-mail comportait une erreur OCR évidente : vérifiez sa correction."
        return None, "L'adresse e-mail détectée n'est pas valide et a été laissée vide."
    return result.normalized, None


_URL_SCHEME_RE = re.compile(r"^https?://", re.IGNORECASE)


def _normalise_http_url(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value.strip():
        return None
    cleaned = value.strip()
    if not _URL_SCHEME_RE.match(cleaned):
        cleaned = f"https://{cleaned}"
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        return None
    if any(char.isspace() for char in cleaned):
        return None
    return cleaned


def _clean_generic_url(value: Any, label: str, warnings: List[str]) -> Optional[str]:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    cleaned = _normalise_http_url(value)
    if cleaned is None:
        warnings.append(f"{label} n'est pas une URL HTTP(S) valide et a été laissé vide.")
    return cleaned


def _clean_url(value: Optional[str], expected_domain: str, label: str) -> Tuple[Optional[str], Optional[str]]:
    if not value or not value.strip():
        return None, None
    cleaned = _normalise_http_url(value)
    parsed = urlparse(cleaned) if cleaned else None
    host = (parsed.hostname or "").lower() if parsed else ""
    if cleaned is None or (host != expected_domain and not host.endswith(f".{expected_domain}")):
        return None, f"{label} ne correspond pas à une URL {expected_domain} valide et a été laissé vide."
    if expected_domain == "linkedin.com" and not parsed.path.lower().startswith("/in/"):
        return None, f"{label} ne correspond pas à un profil LinkedIn valide et a été laissé vide."
    return cleaned, None


def _clean_phone(value: Any) -> Tuple[Optional[str], Optional[str]]:
    if not isinstance(value, str) or not value.strip():
        return None, None
    cleaned = value.strip()
    digits = re.sub(r"\D", "", cleaned)
    if not 8 <= len(digits) <= 15:
        return None, "Le numéro de téléphone détecté n'est pas exploitable et a été laissé vide."

    # Sans indicatif, aucun pays n'est suppose. Le numero local reste visible
    # pour relecture sous une forme bornee a 15 chiffres (donc compatible avec
    # le champ persistant), mais n'est jamais transforme en faux numero
    # international. Le prefixe explicite 00 est equivalent a +, pas invente.
    if cleaned.startswith("00"):
        cleaned = f"+{digits[2:]}"
    elif not cleaned.startswith("+"):
        return digits, "Le numéro de téléphone ne contient pas d'indicatif pays : vérifiez-le."
    if phonenumbers is None:
        international_digits = re.sub(r"\D", "", cleaned)
        return f"+{international_digits}", None
    try:
        parsed = phonenumbers.parse(cleaned, None)
    except phonenumbers.NumberParseException:
        return None, "Le numéro de téléphone détecté n'est pas valide et a été laissé vide."
    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        return None, "Le numéro de téléphone détecté n'est pas valide et a été laissé vide."
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164), None


def _clean_birth_date(value: Optional[str]) -> Tuple[Optional[str], Optional[str]]:
    if not value or not value.strip():
        return None, None
    cleaned = value.strip()
    if not ISO_DATE_RE.match(cleaned):
        return None, "La date de naissance détectée n'est pas dans un format exploitable et a été laissée vide."
    try:
        year, month, day = (int(part) for part in cleaned.split("-"))
        _date(year, month, day)
    except ValueError:
        return None, "La date de naissance détectée n'est pas une date valide et a été laissée vide."
    return cleaned, None


def _apply_field_confidence(personal: Dict[str, Any], warnings: List[str]) -> Dict[str, Any]:
    """Neutralise les champs critiques mal formes ou que l'IA juge peu fiables.

    Deux filtres independants et cumulatifs : un controle de format (toujours
    applique, meme sans score) puis, si l'IA a fourni un `field_confidence`,
    un seuil de confiance. Chaque neutralisation ajoute un message explicite
    dans `warnings` plutot que de faire disparaitre l'information en silence.
    """
    cleaned = dict(personal)
    confidences = personal.get("field_confidence") or {}
    if not isinstance(confidences, dict):
        confidences = {}

    cleaned["email"], email_warning = _clean_email(personal.get("email"))
    cleaned["phone"], phone_warning = _clean_phone(personal.get("phone"))
    cleaned["birth_date"], birth_warning = _clean_birth_date(personal.get("birth_date"))
    cleaned["github_url"], github_warning = _clean_url(personal.get("github_url"), "github.com", "Le lien GitHub")
    cleaned["linkedin_url"], linkedin_warning = _clean_url(
        personal.get("linkedin_url"), "linkedin.com", "Le lien LinkedIn"
    )
    cleaned["website_url"] = _clean_generic_url(personal.get("website_url"), "Le site web", warnings)
    cleaned["portfolio_url"] = _clean_generic_url(personal.get("portfolio_url"), "Le portfolio", warnings)
    for warning in (email_warning, phone_warning, birth_warning, github_warning, linkedin_warning):
        if warning:
            warnings.append(warning)

    age = _bounded_int(personal.get("age"), 0, 120)
    if personal.get("age") is not None and age is None:
        warnings.append("L'âge détecté est incohérent et a été laissé vide.")
    cleaned["age"] = age

    other_links = []
    for item in personal.get("other_links") or []:
        if not isinstance(item, dict):
            continue
        url = _clean_generic_url(item.get("url"), "Un lien professionnel", warnings)
        if url:
            other_links.append(
                CvImportOtherLink(label=str(item.get("label") or "Lien").strip() or "Lien", url=url)
            )
    cleaned["other_links"] = other_links

    for field, label in _FIELD_LABELS.items():
        value = cleaned.get(field)
        if not value:
            continue
        score = confidences.get(field)
        if not isinstance(score, (int, float)):
            continue
        if score < LOW_CONFIDENCE_THRESHOLD:
            cleaned[field] = None
            warnings.append(f"{label} n'a pas pu être déterminé(e) avec suffisamment de certitude : laissé vide.")
        elif score < UNCERTAIN_CONFIDENCE_THRESHOLD:
            warnings.append(f"{label} a une confiance limitée : vérifiez « {value} ».")

    cleaned.pop("field_confidence", None)
    return cleaned


_CUSTOM_SECTION_KINDS = {
    "benevolat", "associations", "publications", "conferences", "prix", "interets",
    "references", "formations_complementaires", "activites", "custom",
}


def _custom_sections_from(structured: Dict[str, Any], warnings: List[str]) -> List[CvImportCustomSection]:
    sections: List[CvImportCustomSection] = []
    for section in structured.get("custom_sections") or []:
        if not isinstance(section, dict):
            continue
        kind_key = _enum_key(section.get("kind"))
        kind = kind_key if kind_key in _CUSTOM_SECTION_KINDS else "custom"
        title = str(section.get("title") or "Autres informations").strip() or "Autres informations"
        entries: List[CvImportCustomSectionEntry] = []
        for entry in section.get("entries") or []:
            if not isinstance(entry, dict) or not any(
                entry.get(field)
                for field in ("title", "subtitle", "organization", "description", "url")
            ):
                continue
            # Les sections libres ne persistent pas encore la precision. Pour
            # ne pas afficher un faux 1er janvier, seules leurs dates journalieres
            # explicites sont conservees.
            start_date, start_precision = _normalize_partial_date(entry.get("start_date"))
            end_date, end_precision = _normalize_partial_date(entry.get("end_date"))
            if start_precision != "day":
                start_date = None
            if end_precision != "day":
                end_date = None
            extra = entry.get("extra")
            if isinstance(extra, dict):
                extra = {str(key): str(value) for key, value in extra.items() if value is not None}
            else:
                extra = None
            entries.append(
                CvImportCustomSectionEntry(
                    title=entry.get("title"),
                    subtitle=entry.get("subtitle"),
                    organization=entry.get("organization"),
                    location=entry.get("location"),
                    start_date=start_date,
                    end_date=end_date,
                    description=entry.get("description"),
                    url=_clean_generic_url(entry.get("url"), "Un lien de section", warnings),
                    extra=extra,
                )
            )
        if entries:
            sections.append(
                CvImportCustomSection(
                    kind=kind,
                    title=title,
                    is_visible=(
                        section.get("is_visible")
                        if isinstance(section.get("is_visible"), bool)
                        else True
                    ),
                    entries=entries,
                )
            )
    return sections


def _calculate_years_experience(experiences: Iterable[CvImportExperience]) -> Optional[int]:
    """Calcule les annees sans compter deux fois les periodes qui se chevauchent."""
    today = _date.today()
    intervals: List[Tuple[_date, _date]] = []
    for experience in experiences:
        if not experience.start_date or experience.start_date_precision == "year":
            continue
        try:
            start = _date.fromisoformat(experience.start_date)
            if experience.is_current:
                end = today
            elif experience.end_date and experience.end_date_precision != "year":
                end = _date.fromisoformat(experience.end_date)
            else:
                continue
        except ValueError:
            continue
        if end >= start:
            intervals.append((start, end))
    if not intervals:
        return None
    intervals.sort(key=lambda item: item[0])
    merged: List[List[_date]] = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        elif end > merged[-1][1]:
            merged[-1][1] = end
    days = sum((end - start).days + 1 for start, end in merged)
    return min(80, int(days / 365.2425))


_JSON_PATH_TOKEN_RE = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]")
_MISSING = object()


def _json_path_tokens(path: str) -> Optional[List[Any]]:
    if not isinstance(path, str) or not path.startswith("$."):
        return None
    matches = list(_JSON_PATH_TOKEN_RE.finditer(path[1:]))
    if not matches or "".join(match.group(0) for match in matches) != path[1:]:
        return None
    return [match.group(1) if match.group(1) is not None else int(match.group(2)) for match in matches]


def _json_path_get(document: Any, path: str) -> Any:
    tokens = _json_path_tokens(path)
    if tokens is None:
        return _MISSING
    current = document
    for token in tokens:
        if isinstance(token, int):
            if not isinstance(current, list) or token >= len(current):
                return _MISSING
            current = current[token]
        else:
            if not isinstance(current, dict) or token not in current:
                return _MISSING
            current = current[token]
    return current


def _json_path_null(document: Any, path: str) -> bool:
    tokens = _json_path_tokens(path)
    if not tokens:
        return False
    current = document
    for token in tokens[:-1]:
        if isinstance(token, int):
            if not isinstance(current, list) or token >= len(current):
                return False
            current = current[token]
        else:
            if not isinstance(current, dict) or token not in current:
                return False
            current = current[token]
    last = tokens[-1]
    if isinstance(last, int) and isinstance(current, list) and last < len(current):
        current[last] = None
        return True
    if isinstance(last, str) and isinstance(current, dict) and last in current:
        current[last] = None
        return True
    return False


def _iter_evidenced_leaf_paths(value: Any, path: str = "$") -> Iterable[str]:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in {"field_evidence", "warnings", "field_confidence"} or str(key).startswith("_"):
                continue
            yield from _iter_evidenced_leaf_paths(child, f"{path}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from _iter_evidenced_leaf_paths(child, f"{path}[{index}]")
    elif value is not None and value != "":
        yield path


def _compact_index_map(value: Any, predicate) -> Dict[int, int]:
    if not isinstance(value, list):
        return {}
    retained = [index for index, item in enumerate(value) if predicate(item)]
    return {source_index: target_index for target_index, source_index in enumerate(retained)}


def _evidence_index_maps(structured: Dict[str, Any]) -> Dict[str, Dict[int, int]]:
    """Decrit les compactages appliques par les builders de listes.

    Les chemins de preuve sont ceux de la sortie IA. Quand une ligne
    incomplete est retiree, ses suivantes changent d'indice dans le draft :
    ces cartes permettent de remapper les JSONPath sans attribuer une preuve a
    la mauvaise experience/formation.
    """

    maps: Dict[str, Dict[int, int]] = {}
    definitions = {
        "experiences": lambda item: isinstance(item, dict) and bool(item.get("job_title")) and bool(item.get("company")),
        "education": lambda item: isinstance(item, dict) and bool(item.get("degree")) and bool(item.get("institution")),
        "skill_details": lambda item: isinstance(item, dict) and bool(item.get("name")),
        "languages": lambda item: isinstance(item, dict) and bool(item.get("name")),
        "certifications": lambda item: isinstance(item, dict) and bool(item.get("name")),
        "projects": lambda item: isinstance(item, dict) and bool(item.get("name")),
        "skills": lambda item: isinstance(item, str) and bool(item.strip()),
    }
    for key, predicate in definitions.items():
        maps[f"$.{key}"] = _compact_index_map(structured.get(key), predicate)

    personal = structured.get("personal_info")
    if isinstance(personal, dict):
        maps["$.personal_info.other_links"] = _compact_index_map(
            personal.get("other_links"),
            lambda item: isinstance(item, dict) and _normalise_http_url(item.get("url")) is not None,
        )

    # Listes de textes imbriquees dans une ligne conservee.
    nested_keys = {
        "experiences": ("missions", "achievements", "technologies"),
        "education": ("projects",),
        "projects": ("technologies", "achievements"),
    }
    for collection, child_keys in nested_keys.items():
        rows = structured.get(collection)
        if not isinstance(rows, list):
            continue
        for source_index, target_index in maps[f"$.{collection}"].items():
            row = rows[source_index]
            for child_key in child_keys:
                maps[f"$.{collection}[{target_index}].{child_key}"] = _compact_index_map(
                    row.get(child_key),
                    lambda item: isinstance(item, str) and bool(item.strip()),
                )

    custom_sections = structured.get("custom_sections")
    if isinstance(custom_sections, list):
        entry_predicate = lambda entry: isinstance(entry, dict) and any(
            entry.get(field) for field in ("title", "subtitle", "organization", "description", "url")
        )
        section_map = _compact_index_map(
            custom_sections,
            lambda section: isinstance(section, dict)
            and bool(_compact_index_map(section.get("entries"), entry_predicate)),
        )
        maps["$.custom_sections"] = section_map
        for source_index, target_index in section_map.items():
            maps[f"$.custom_sections[{target_index}].entries"] = _compact_index_map(
                custom_sections[source_index].get("entries"), entry_predicate
            )
    return maps


def _remap_evidence_paths(
    evidence: Dict[str, CvImportFieldEvidence],
    index_maps: Dict[str, Dict[int, int]],
) -> Dict[str, CvImportFieldEvidence]:
    remapped: Dict[str, CvImportFieldEvidence] = {}
    for original_path, item in evidence.items():
        path = original_path
        keep = True
        # Parents avant enfants : les prefixes imbriques utilisent deja le
        # nouvel indice du parent.
        for prefix, index_map in sorted(index_maps.items(), key=lambda pair: pair[0].count("[")):
            match = re.match(rf"^{re.escape(prefix)}\[(\d+)\]", path)
            if not match:
                continue
            source_index = int(match.group(1))
            if source_index not in index_map:
                keep = False
                break
            path = f"{prefix}[{index_map[source_index]}]{path[match.end():]}"
        if keep and path not in remapped:
            remapped[path] = item
    return remapped


def _prune_evidence_for_final_values(
    evidence: Dict[str, CvImportFieldEvidence],
    draft: CvImportDraft,
) -> Dict[str, CvImportFieldEvidence]:
    final_data = draft.model_dump(exclude={"field_evidence", "warnings", "raw_text", "ai_structured"})
    return {
        path: item
        for path, item in evidence.items()
        if (value := _json_path_get(final_data, path)) is not _MISSING and value is not None and value != ""
    }


_ISO_DATE_VALUE_RE = re.compile(r"(\d{4})(?:-(\d{2})(?:-\d{2})?)?")
_URL_PREFIX_RE = re.compile(r"^(?:https?://)?(?:www\.)?", re.IGNORECASE)
# Sous ce nombre de mots, une valeur doit se retrouver entierement dans le bloc ;
# au-dela (description, puce), une correction OCR ponctuelle du LLM est toleree.
_SHORT_VALUE_WORDS = 4
_LONG_VALUE_MIN_COVERAGE = 0.85


def _source_tokens(text: str) -> Set[str]:
    """Mots d'un texte sans casse ni accents ; les ecritures non latines (arabe) sont conservees."""
    decomposed = unicodedata.normalize("NFKD", text)
    folded = "".join(char for char in decomposed if not unicodedata.combining(char)).casefold()
    return set(re.findall(r"\w+", folded))


def _supporting_block(value: Any, blocks: Sequence[Tuple[Any, Any, Set[str]]]) -> Optional[Tuple[Any, Any]]:
    """Bloc source dont le texte contient reellement `value`, ou None (valeur introuvable)."""
    text = str(value).strip()
    date_match = _ISO_DATE_VALUE_RE.fullmatch(text)
    if date_match:
        # "2022-03" normalise par le LLM depuis "Mars 2022" ou "03/2022".
        year, month = date_match.group(1), date_match.group(2)
        month_tokens: Set[str] = set()
        if month:
            month_tokens = {month, str(int(month))}
            month_tokens.update(name for name, number in _MONTH_NUMBERS.items() if number == int(month))
        for page, block, tokens in blocks:
            if year in tokens and (not month_tokens or month_tokens & tokens):
                return page, block
        return None

    digits = re.sub(r"\D", "", text)
    if len(digits) >= 6 and len(digits) >= 0.6 * len(re.sub(r"\s", "", text)):
        # Telephone ou identifiant reformate : seuls les chiffres font foi.
        for page, block, _tokens in blocks:
            if digits in re.sub(r"\D", "", block.text):
                return page, block
        return None

    words = _source_tokens(_URL_PREFIX_RE.sub("", text))
    if not words or not blocks:
        return None
    page, block, tokens = max(blocks, key=lambda item: len(words & item[2]))
    required = len(words) if len(words) <= _SHORT_VALUE_WORDS else _LONG_VALUE_MIN_COVERAGE * len(words)
    return (page, block) if len(words & tokens) >= required else None


def _validated_evidence(
    structured: Dict[str, Any],
    ocr_document: Optional[ocr_service.OcrDocument],
    warnings: List[str],
) -> Dict[str, CvImportFieldEvidence]:
    """Valide les identifiants IA et les enrichit depuis la source OCR reelle."""
    if ocr_document is None:
        return {}

    block_index: Dict[str, Tuple[Any, Any]] = {}
    for page in ocr_document.pages:
        for block in page.blocks:
            block_index[block.block_id] = (page, block)

    raw_evidence = structured.get("field_evidence")
    if not isinstance(raw_evidence, dict):
        raw_evidence = {}
    validated: Dict[str, CvImportFieldEvidence] = {}
    rejected_paths: Set[str] = set()
    uncertain_paths: Set[str] = set()

    for path, item in raw_evidence.items():
        value = _json_path_get(structured, path)
        if not isinstance(item, Mapping) or value is _MISSING or value is None or value == "":
            continue
        block_id = item.get("block_id")
        if not isinstance(block_id, str) or block_id not in block_index:
            _json_path_null(structured, path)
            rejected_paths.add(path)
            continue
        try:
            score = float(item.get("interpretation_confidence"))
        except (TypeError, ValueError):
            score = -1.0
        has_conflict = item.get("conflict") is True or bool(item.get("conflicting_block_ids"))
        if not 0.0 <= score <= 1.0 or has_conflict:
            _json_path_null(structured, path)
            rejected_paths.add(path)
            continue
        page, block = block_index[block_id]
        if score < LOW_CONFIDENCE_THRESHOLD:
            _json_path_null(structured, path)
            rejected_paths.add(path)
            continue
        validated[path] = CvImportFieldEvidence(
            source_text=block.text,
            page=page.page_number,
            bbox=list(block.bbox) if block.bbox is not None else None,
            block_id=block.block_id,
            coordinate_space=block.coordinate_space,
            layout_confidence=block.layout_confidence,
            interpretation_confidence=score,
            ocr_confidence=block.ocr_confidence,
        )
        if score < UNCERTAIN_CONFIDENCE_THRESHOLD:
            uncertain_paths.add(path)

    # Le modele oublie par moments une grande partie de `field_evidence` alors que
    # ses valeurs sont justes (mesure : 13 preuves pour 63 valeurs, sur un CV par
    # ailleurs complet). Une valeur sans preuve n'est donc effacee que si elle est
    # reellement introuvable dans le document : le controle se fait sur le texte
    # source, plus sur la seule declaration du modele. Sa confiance reste vide.
    searchable = [
        (page, block, _source_tokens(block.text)) for page, block in block_index.values()
    ]
    missing_paths: Set[str] = set()
    recovered = 0
    for path in set(_iter_evidenced_leaf_paths(structured)) - set(validated):
        value = _json_path_get(structured, path)
        if isinstance(value, bool):
            continue  # is_current, is_visible : deduits, ce ne sont pas des citations du document
        support = _supporting_block(value, searchable)
        if support is None:
            _json_path_null(structured, path)
            missing_paths.add(path)
            continue
        page, block = support
        recovered += 1
        validated[path] = CvImportFieldEvidence(
            source_text=block.text,
            page=page.page_number,
            bbox=list(block.bbox) if block.bbox is not None else None,
            block_id=block.block_id,
            coordinate_space=block.coordinate_space,
            layout_confidence=block.layout_confidence,
            ocr_confidence=block.ocr_confidence,
        )
    if recovered:
        logger.info("cv_import evidence_recovered count=%d missing=%d", recovered, len(missing_paths))
    if missing_paths:
        warnings.append(
            f"{len(missing_paths)} valeur(s) sans bloc source vérifiable ont été laissées vides."
        )
    if rejected_paths:
        warnings.append(
            f"{len(rejected_paths)} valeur(s) avec une preuve invalide ou trop peu fiable ont été laissées vides."
        )
    if uncertain_paths:
        warnings.append(
            f"{len(uncertain_paths)} valeur(s) ont une confiance limitée et doivent être vérifiées."
        )
    return validated


def _validation_feedback(error: Optional[Exception]) -> str:
    """Resume des erreurs de validation pour la relance : emplacements et regles, jamais les valeurs."""
    errors = getattr(error, "errors", None)
    if callable(errors):
        try:
            items = [
                "{0}: {1}".format(".".join(str(part) for part in item.get("loc", ())), item.get("msg", ""))
                for item in errors()[:10]
            ]
            if items:
                return "; ".join(items)
        except Exception:  # pragma: no cover - forme d'erreur inattendue
            pass
    if isinstance(error, ai_service.AIInvalidJSONError):
        return "la reponse n'etait pas un objet JSON valide"
    return "structure non conforme au schema ({0})".format(type(error).__name__)


def build_draft(
    raw_text: str,
    ocr_document: Optional[ocr_service.OcrDocument] = None,
    extra_warnings: Sequence[str] = (),
) -> CvImportDraft:
    """Structure le texte extrait via l'IA, ou degrade proprement si indisponible."""
    if not ai_service.is_configured():
        logger.info("cv_import ai_skipped reason=not_configured")
        return CvImportDraft(
            raw_text=raw_text,
            ai_structured=False,
            warnings=[
                *extra_warnings,
                "Le service IA n'est pas configuré : le texte extrait est fourni tel quel, à compléter manuellement.",
            ],
        )

    t0 = time.monotonic()
    first_error: Optional[Exception] = None
    try:
        with pipeline_timing.stage("llm"):
            structured = ai_service.parse_cv_text(raw_text)
    except ai_service.AIInvalidJSONError as exc:
        # Reponse non JSON : traitee comme un echec de validation (une relance).
        structured, first_error = None, exc
    except ai_service.CVTextTooLongError:
        logger.warning("cv_import ai_skipped reason=input_too_long text_len=%d", len(raw_text))
        return CvImportDraft(
            raw_text=raw_text,
            ai_structured=False,
            warnings=[
                *extra_warnings,
                "Le texte extrait dépasse la limite de 60 000 caractères : il n'a pas été tronqué et doit "
                "être repris manuellement.",
            ],
        )
    except ai_service.AIResponseTruncatedError:
        logger.warning("cv_import ai_failed reason=truncated_output")
        return CvImportDraft(
            raw_text=raw_text,
            ai_structured=False,
            warnings=[
                *extra_warnings,
                "La réponse de structuration IA a été tronquée : aucune valeur partielle n'a été retenue; "
                "le texte extrait est fourni tel quel.",
            ],
        )
    except ai_service.AIServiceUnavailableError as exc:
        logger.warning(
            "cv_import ai_failed ai_ms=%d error_type=%s",
            int((time.monotonic() - t0) * 1000),
            type(exc).__name__,
        )
        return CvImportDraft(
            raw_text=raw_text,
            ai_structured=False,
            warnings=[
                *extra_warnings,
                "Le service IA n'a pas pu structurer ce CV pour le moment : le texte extrait est fourni tel quel, "
                "à compléter manuellement.",
            ],
        )

    logger.info("cv_import ai_done ai_ms=%d", int((time.monotonic() - t0) * 1000))

    if structured is not None:
        try:
            with pipeline_timing.stage("normalize"):
                return _build_structured_draft(structured, raw_text, ocr_document, extra_warnings)
        except (AttributeError, TypeError, ValueError) as exc:
            first_error = exc

    # Une reponse JSON peut etre syntaxiquement valide mais ne pas respecter le
    # contrat (liste a la place d'un objet, texte trop long, etc.). Une seule
    # relance, avec les erreurs de validation en consigne ; si elle echoue
    # aussi, aucun brouillon partiel n'est presente comme complet. Aucun
    # contenu du CV n'est inclus dans les logs.
    logger.warning("cv_import ai_retry reason=invalid_structure error_type=%s", type(first_error).__name__)
    try:
        with pipeline_timing.stage("llm"):
            structured = ai_service.parse_cv_text(raw_text, correction=_validation_feedback(first_error))
        with pipeline_timing.stage("normalize"):
            return _build_structured_draft(structured, raw_text, ocr_document, extra_warnings)
    except (ai_service.AIError, AttributeError, TypeError, ValueError) as exc:
        logger.warning("cv_import ai_failed reason=invalid_structure error_type=%s", type(exc).__name__)
        return CvImportDraft(
            raw_text=raw_text,
            ai_structured=False,
            warnings=[
                *extra_warnings,
                "La réponse de structuration IA était incomplète ou invalide : aucune valeur partielle n'a "
                "été retenue; le texte extrait est fourni tel quel.",
            ],
        )


def _build_structured_draft(
    structured: Dict[str, Any],
    raw_text: str,
    ocr_document: Optional[ocr_service.OcrDocument],
    extra_warnings: Sequence[str],
) -> CvImportDraft:
    """Valide et assemble une reponse IA deja decodee."""

    warnings = [
        *extra_warnings,
        "Les informations détectées doivent être vérifiées : l'extraction automatique peut contenir des erreurs.",
    ]
    if structured.pop("_ai_fallback_model", None):
        warnings.append(
            "Le modèle IA principal était momentanément indisponible : ce CV a été structuré avec un modèle "
            "de secours, la relecture est donc d'autant plus importante."
        )
    # Avertissements exprimes par l'IA elle-meme (doutes, conflits entre
    # plusieurs lectures possibles) : voir la consigne `warnings` du prompt.
    ai_warnings = structured.get("warnings")
    if isinstance(ai_warnings, list):
        warnings.extend(str(item) for item in ai_warnings if item)

    structured = _normalise_extracted_strings(structured)
    field_evidence = _validated_evidence(structured, ocr_document, warnings)
    field_evidence = _remap_evidence_paths(field_evidence, _evidence_index_maps(structured))
    personal = _apply_field_confidence(structured.get("personal_info") or {}, warnings)

    experiences = _experiences_from(structured)
    original_experiences = [item for item in structured.get("experiences") or [] if isinstance(item, dict)]
    if len(experiences) < len(original_experiences):
        warnings.append(
            "Une ou plusieurs expériences incomplètes (poste ou entreprise absent) ont été ignorées."
        )
    education = _education_from(structured)
    original_education = [item for item in structured.get("education") or [] if isinstance(item, dict)]
    if len(education) < len(original_education):
        warnings.append(
            "Une ou plusieurs formations incomplètes (diplôme ou établissement absent) ont été ignorées."
        )
    skills, skill_details = _skills_from(structured)

    raw_target_experience_level = structured.get("target_experience_level")
    target_experience_level = _enum_key(raw_target_experience_level)
    if target_experience_level not in _TARGET_EXPERIENCE_LEVELS:
        if raw_target_experience_level is not None:
            warnings.append("Le niveau d'expérience cible détecté n'est pas reconnu et a été laissé vide.")
        target_experience_level = None

    calculated_years = _calculate_years_experience(experiences)
    declared_years = _bounded_int(structured.get("years_experience"), 0, 80)
    if calculated_years is not None:
        if declared_years is not None and abs(declared_years - calculated_years) > 1:
            warnings.append(
                "Le total d'expérience annoncé ne correspond pas aux périodes détectées : il a été recalculé."
            )
        years_experience = calculated_years
    else:
        years_experience = declared_years

    # Un age qui contredit une date de naissance complete est plus probablement
    # une mauvaise attribution OCR qu'une information fiable.
    if personal.get("age") is not None and personal.get("birth_date"):
        born = _date.fromisoformat(personal["birth_date"])
        today = _date.today()
        age_from_birth = today.year - born.year - ((today.month, today.day) < (born.month, born.day))
        if abs(personal["age"] - age_from_birth) > 1:
            personal["age"] = None
            warnings.append("L'âge détecté contredit la date de naissance et a été laissé vide.")

    # Preserve l'ordre tout en evitant de montrer plusieurs fois le meme
    # avertissement (plusieurs URL invalides peuvent produire le meme texte).
    warnings = list(dict.fromkeys(warnings))

    draft = CvImportDraft(
        personal_info=CvImportPersonalInfo(
            first_name=personal.get("first_name"),
            last_name=personal.get("last_name"),
            full_name=personal.get("full_name"),
            headline=personal.get("headline"),
            email=personal.get("email"),
            phone=personal.get("phone"),
            birth_date=personal.get("birth_date"),
            age=personal.get("age"),
            address=personal.get("address"),
            postal_code=personal.get("postal_code"),
            city=personal.get("city"),
            region=personal.get("region"),
            country=personal.get("country"),
            driving_license=personal.get("driving_license"),
            nationality=personal.get("nationality"),
            website_url=personal.get("website_url"),
            portfolio_url=personal.get("portfolio_url"),
            linkedin_url=personal.get("linkedin_url"),
            github_url=personal.get("github_url"),
            other_links=personal.get("other_links") or [],
        ),
        professional_summary=structured.get("professional_summary"),
        professional_objective=structured.get("professional_objective"),
        target_job_title=structured.get("target_job_title"),
        target_job_description=structured.get("target_job_description"),
        target_sector=structured.get("target_sector"),
        target_experience_level=target_experience_level,
        years_experience=years_experience,
        experiences=experiences,
        education=education,
        skills=skills,
        skill_details=skill_details,
        languages=_languages_from(structured),
        certifications=_certifications_from(structured, warnings),
        projects=_projects_from(structured, warnings),
        custom_sections=_custom_sections_from(structured, warnings),
        field_evidence={},
        raw_text=raw_text,
        ai_structured=True,
        warnings=list(dict.fromkeys(warnings)),
    )
    draft, field_evidence = _deduplicate_draft(draft, field_evidence)
    pruned_evidence = _prune_evidence_for_final_values(field_evidence, draft)
    if len(pruned_evidence) < len(field_evidence):
        draft.warnings.append(
            "Une ou plusieurs preuves ne correspondaient plus à une valeur retenue et ont été écartées."
        )
    draft.field_evidence = pruned_evidence
    return draft


def _normalise_extracted_strings(value: Any) -> Any:
    """Clean unambiguous OCR artifacts while preserving list positions."""
    if isinstance(value, str):
        value = value.replace("\u200b", "").replace("\ufeff", "").replace("\u00ad", "")
        return "\n".join(re.sub(r"[^\S\n]+", " ", line).strip() for line in value.splitlines()).strip()
    if isinstance(value, list):
        return [_normalise_extracted_strings(item) for item in value]
    if isinstance(value, dict):
        return {key: item if key in {"field_evidence", "field_confidence"} else _normalise_extracted_strings(item)
                for key, item in value.items()}
    return value


def _deduplicate_draft(draft: CvImportDraft, evidence: Dict[str, CvImportFieldEvidence]):
    """Remove only identical rows/strings, then remap every retained evidence path."""
    data = draft.model_dump()
    maps = {}
    def visit(value, path):
        if isinstance(value, dict):
            return {key: visit(item, f"{path}.{key}") for key, item in value.items()}
        if not isinstance(value, list):
            return value
        kept, seen, index_map = [], set(), {}
        for index, item in enumerate(value):
            # Distinct experiences must never be merged on title/company alone.
            key = item.casefold() if isinstance(item, str) else repr(item)
            if key in seen:
                continue
            seen.add(key)
            index_map[index] = len(kept)
            kept.append(visit(item, f"{path}[{len(kept)}]"))
        maps[path] = index_map
        return kept
    for name in ("personal_info", "experiences", "education", "skills", "skill_details",
                 "languages", "certifications", "projects", "custom_sections"):
        data[name] = visit(data[name], f"$.{name}")
    return CvImportDraft.model_validate(data), _remap_evidence_paths(evidence, maps)


def _duration_months(start, start_precision, end, end_precision, is_current):
    """Calendar-month duration, absent when only years are known."""
    if not start or start_precision not in {"month", "day"}:
        return None
    if not is_current and (not end or end_precision not in {"month", "day"}):
        return None
    start_date = _date.fromisoformat(start)
    end_date = _date.today() if is_current else _date.fromisoformat(end)
    if end_date < start_date:
        return None
    months = (end_date.year - start_date.year) * 12 + end_date.month - start_date.month
    if start_precision == "day" and (is_current or end_precision == "day") and end_date.day < start_date.day:
        months -= 1
    return max(0, min(1440, months))
