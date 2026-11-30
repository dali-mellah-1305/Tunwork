"""Export d'une lettre de motivation en PDF (texte selectionnable) ou DOCX (editable).

Contrairement au CV (une page imposee, voir `cv_export_service`), une lettre se
pagine naturellement : aucune regle de page unique, mais une mise en page A4
professionnelle (marges, interligne, formule de politesse jamais separee de la
signature).

PDF  : un HTML construit ICI a partir des donnees (jamais d'HTML fourni par le
       client ; tout est echappe), rendu par Chromium headless (Playwright, deja
       requis par l'export CV) -> vrai texte vectoriel, polices embarquees.
DOCX : python-docx, paragraphes et styles natifs (pas de zones de texte), A4.

Les deux formats partent du MEME `LetterLayout`, donc du meme contenu : la
derniere version ENREGISTREE de la lettre, jamais la reponse initiale de l'IA.
"""

import asyncio
import html
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from typing import List, Optional, Tuple

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt
from playwright.async_api import async_playwright

from app.core.config import settings
from app.models_mongo.cover_letter import CoverLetter
from app.schemas.cover_letter import LetterExportFormat
from app.services.cv_export_service import A4_HEIGHT_MM, A4_WIDTH_MM, MEDIA_TYPES, _run_in_proactor_loop

MARGIN_TOP_MM = 22
MARGIN_SIDE_MM = 24
FILENAME_PREFIX = "Lettre_Motivation"
FILENAME_SEGMENT_MAX = 30
FONT_STACK = "Calibri, Carlito, 'Liberation Sans', Arial, sans-serif"
DOCX_FONT = "Calibri"

_MONTHS = {
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
           "novembre", "décembre"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
}
_SUBJECT_LABEL = {"fr": "Objet", "en": "Subject"}
_PARAGRAPH_SPLIT_RE = re.compile(r"\n\s*\n")


class CoverLetterExportError(Exception):
    """Le rendu du document a echoue (navigateur indisponible, etc.)."""


@dataclass(frozen=True)
class LetterLayout:
    language: str
    sender_lines: List[str]
    recipient_lines: List[str]
    date_line: str
    subject_label: str
    subject: str
    salutation: str
    paragraphs: List[str]
    closing: str
    signature: str


def format_date(day: date, language: str) -> str:
    months = _MONTHS.get(language, _MONTHS["fr"])
    return "{0} {1} {2}".format(day.day, months[day.month - 1], day.year)


def build_layout(letter: CoverLetter, today: Optional[date] = None) -> LetterLayout:
    """Projette la lettre enregistree en blocs de document. Les elements absents sont simplement omis."""
    today = today or date.today()
    language = letter.language if letter.language in _MONTHS else "fr"
    sender = letter.sender or {}
    sender_lines = [
        line
        for line in (sender.get("full_name"), sender.get("address"), sender.get("location"), sender.get("phone"),
                     sender.get("email"))
        if line
    ]
    recipient_lines = [line for line in (letter.company_name, letter.company_location) if line]
    date_text = format_date(today, language)
    place = sender.get("city")
    if place:
        date_line = "{0}, le {1}".format(place, date_text) if language == "fr" else "{0}, {1}".format(place, date_text)
    else:
        date_line = date_text
    paragraphs = [part.strip() for part in _PARAGRAPH_SPLIT_RE.split(letter.body) if part.strip()]
    return LetterLayout(
        language=language,
        sender_lines=sender_lines,
        recipient_lines=recipient_lines,
        date_line=date_line,
        subject_label=_SUBJECT_LABEL[language],
        subject=letter.subject,
        salutation=letter.salutation,
        paragraphs=paragraphs,
        closing=letter.closing,
        signature=sender.get("full_name") or "",
    )


# ---------------------------------------------------------------------------
# Nom de fichier
# ---------------------------------------------------------------------------


def _filename_segment(value: Optional[str]) -> str:
    """Segment ASCII (accents translitteres), mots separes par `-`, sans caractere interdit."""
    if not value:
        return ""
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    words = re.findall(r"[A-Za-z0-9]+", ascii_text)
    return "-".join(words)[:FILENAME_SEGMENT_MAX].strip("-")


def build_filename(letter: CoverLetter, fmt: str) -> str:
    """`Lettre_Motivation_<Nom>_<Poste>_<Entreprise>.<fmt>` ; un segment absent est omis."""
    segments = [
        _filename_segment((letter.sender or {}).get("full_name")),
        _filename_segment(letter.job_title),
        _filename_segment(letter.company_name),
    ]
    return "_".join([FILENAME_PREFIX] + [segment for segment in segments if segment]) + "." + fmt


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------


def _esc_lines(lines: List[str]) -> str:
    return "<br>".join(html.escape(line) for line in lines)


def _esc_paragraph(text: str) -> str:
    return html.escape(text).replace("\n", "<br>")


def render_html(layout: LetterLayout) -> str:
    """Document HTML autonome (aucune ressource externe), tout contenu echappe."""
    parts: List[str] = []
    if layout.sender_lines:
        name, *rest = layout.sender_lines
        sender = "<strong>{0}</strong>".format(html.escape(name))
        if rest:
            sender += "<br>" + _esc_lines(rest)
        parts.append('<div class="sender">{0}</div>'.format(sender))
    if layout.recipient_lines:
        parts.append('<div class="recipient">{0}</div>'.format(_esc_lines(layout.recipient_lines)))
    parts.append('<div class="date">{0}</div>'.format(html.escape(layout.date_line)))
    parts.append(
        '<p class="subject"><strong>{0}&nbsp;:</strong> {1}</p>'.format(
            html.escape(layout.subject_label), html.escape(layout.subject)
        )
        if layout.language == "fr"
        else '<p class="subject"><strong>{0}:</strong> {1}</p>'.format(
            html.escape(layout.subject_label), html.escape(layout.subject)
        )
    )
    parts.append('<p class="salutation">{0}</p>'.format(html.escape(layout.salutation)))
    parts.extend('<p class="body">{0}</p>'.format(_esc_paragraph(paragraph)) for paragraph in layout.paragraphs)
    closing = '<p class="closing">{0}</p>'.format(html.escape(layout.closing))
    signature = '<p class="signature">{0}</p>'.format(html.escape(layout.signature)) if layout.signature else ""
    # La formule de politesse reste toujours avec la signature (jamais seule en haut de page).
    parts.append('<div class="end">{0}{1}</div>'.format(closing, signature))

    return (
        '<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><title>{title}</title><style>'
        "@page {{ size: A4; margin: {top}mm {side}mm; }}"
        "html, body {{ margin: 0; padding: 0; }}"
        "body {{ font-family: {font}; font-size: 11pt; line-height: 1.45; color: #1c1b17; }}"
        ".sender {{ margin-bottom: 14mm; }}"
        ".recipient {{ margin-left: 95mm; margin-bottom: 8mm; }}"
        ".date {{ text-align: right; margin-bottom: 10mm; }}"
        "p {{ margin: 0 0 4.5mm 0; orphans: 3; widows: 3; }}"
        ".subject {{ margin-bottom: 8mm; }}"
        ".end {{ break-inside: avoid; page-break-inside: avoid; margin-top: 6mm; }}"
        ".signature {{ margin-top: 12mm; font-weight: 600; }}"
        "</style></head><body>{content}</body></html>"
    ).format(
        lang=layout.language,
        title=html.escape(layout.subject),
        top=MARGIN_TOP_MM,
        side=MARGIN_SIDE_MM,
        font=FONT_STACK,
        content="".join(parts),
    )


async def _render_pdf(document_html: str) -> bytes:
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                page.set_default_timeout(settings.CV_EXPORT_NAVIGATION_TIMEOUT_MS)
                # Document autonome : aucune ressource externe n'est chargee.
                await page.set_content(document_html, wait_until="load")
                await page.emulate_media(media="print")
                return await page.pdf(format="A4", prefer_css_page_size=True, print_background=False)
            finally:
                await browser.close()
    except Exception as exc:  # pragma: no cover - depend de l'environnement (navigateur)
        raise CoverLetterExportError("Le rendu de la lettre a echoue.") from exc


# ---------------------------------------------------------------------------
# DOCX
# ---------------------------------------------------------------------------


def _set_language(document: Document, language: str) -> None:
    """Langue de correction du document (style Normal) : accents et orthographe corrects dans Word."""
    rpr = document.styles["Normal"].element.get_or_add_rPr()
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "fr-FR" if language == "fr" else "en-GB")
    rpr.append(lang)


def _style_normal(document: Document, language: str) -> None:
    normal = document.styles["Normal"]
    normal.font.name = DOCX_FONT
    normal.font.size = Pt(11)
    rfonts = normal.element.get_or_add_rPr().get_or_add_rFonts()
    for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attribute), DOCX_FONT)
    _set_language(document, language)


def _paragraph(
    document: Document,
    text: str,
    *,
    bold: bool = False,
    after_pt: float = 8,
    align: Optional[int] = None,
    left_indent_mm: float = 0,
    keep_with_next: bool = False,
    keep_together: bool = False,
):
    paragraph = document.add_paragraph()
    lines = text.split("\n")
    for index, line in enumerate(lines):
        run = paragraph.add_run(line)
        run.bold = bold
        if index < len(lines) - 1:
            run.add_break()
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(after_pt)
    fmt.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    fmt.line_spacing = 1.15
    fmt.keep_with_next = keep_with_next
    fmt.keep_together = keep_together
    fmt.widow_control = True
    if left_indent_mm:
        fmt.left_indent = Mm(left_indent_mm)
    if align is not None:
        paragraph.alignment = align
    return paragraph


def build_docx(layout: LetterLayout) -> bytes:
    document = Document()
    for section in document.sections:
        section.page_width = Mm(A4_WIDTH_MM)
        section.page_height = Mm(A4_HEIGHT_MM)
        section.top_margin = Mm(MARGIN_TOP_MM)
        section.bottom_margin = Mm(MARGIN_TOP_MM)
        section.left_margin = Mm(MARGIN_SIDE_MM)
        section.right_margin = Mm(MARGIN_SIDE_MM)
    _style_normal(document, layout.language)

    if layout.sender_lines:
        name, *rest = layout.sender_lines
        _paragraph(document, name, bold=True, after_pt=0 if rest else 24, keep_with_next=True)
        if rest:
            _paragraph(document, "\n".join(rest), after_pt=24, keep_with_next=True)
    if layout.recipient_lines:
        _paragraph(document, "\n".join(layout.recipient_lines), after_pt=14, left_indent_mm=95, keep_with_next=True)
    _paragraph(document, layout.date_line, after_pt=22, align=WD_ALIGN_PARAGRAPH.RIGHT, keep_with_next=True)

    subject = document.add_paragraph()
    label = "{0} : ".format(layout.subject_label) if layout.language == "fr" else "{0}: ".format(layout.subject_label)
    subject.add_run(label).bold = True
    subject.add_run(layout.subject)
    subject.paragraph_format.space_after = Pt(18)
    subject.paragraph_format.keep_with_next = True

    _paragraph(document, layout.salutation, after_pt=10, keep_with_next=True)
    for paragraph in layout.paragraphs:
        _paragraph(document, paragraph, after_pt=10)
    # Formule de politesse et signature restent ensemble sur la meme page.
    _paragraph(document, layout.closing, after_pt=28 if layout.signature else 0, keep_with_next=True, keep_together=True)
    if layout.signature:
        _paragraph(document, layout.signature, bold=True, after_pt=0, keep_together=True)

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Point d'entree
# ---------------------------------------------------------------------------


async def export_letter(letter: CoverLetter, fmt: LetterExportFormat) -> Tuple[bytes, str, str]:
    """Retourne `(contenu, type_media, nom_de_fichier)` pour la version ENREGISTREE de la lettre."""
    layout = build_layout(letter)
    if fmt == "docx":
        content = build_docx(layout)
    else:
        loop = asyncio.get_running_loop()
        # Meme boucle dediee que l'export CV : Playwright a besoin d'une Proactor loop sous Windows.
        content = await loop.run_in_executor(None, _run_in_proactor_loop, _render_pdf(render_html(layout)))
    return content, MEDIA_TYPES[fmt], build_filename(letter, fmt)
