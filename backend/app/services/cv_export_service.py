"""Export du CV en PDF/PNG/JPEG ou DOCX.

PDF/PNG/JPEG partagent un seul mecanisme : un navigateur headless
(Playwright) charge la page d'impression du frontend (/cv/{id}/print, qui
rend `CvDocument` - le meme composant que l'apercu affiche a l'ecran) et en
capture le rendu. Fidelite visuelle garantie par construction : aucun
template HTML/CSS n'est duplique cote backend. Cote frontend,
`useFitToOnePage` reduit espacements/polices (et un `zoom` CSS en dernier
recours) pour que ce rendu tienne toujours sur une page A4, quel que soit le
volume de contenu - garantie qui s'applique donc a ces trois formats.

DOCX ne peut pas venir de cette meme capture (un .docx est un document
structure, pas une image) : il est construit directement a partir des
donnees du CV via python-docx, avec une mise en forme generique (pas de
reprise des couleurs/polices du design choisi). Consequence : la garantie
"une page" ne s'applique pas au DOCX - python-docx ne mesure ni ne pagine
le document (c'est Word qui le fait a l'ouverture), une garantie stricte
demanderait un moteur de mise en page reel (ex. rendu headless LibreOffice).
"""

import asyncio
import io
import re
import sys
import unicodedata
from datetime import date
from typing import Coroutine, Literal, Optional, Tuple

from docx import Document
from playwright.async_api import async_playwright

from app.core.config import settings
from app.core.security import create_access_token
from app.models_mongo.cv import Cv

CvExportFormat = Literal["pdf", "docx", "png", "jpeg"]

# Jeton volontairement tres court : sert uniquement a authentifier le
# navigateur headless le temps de charger une page, jamais transmis au
# candidat ni journalise.
EXPORT_TOKEN_EXPIRE_MINUTES = 2

# Largeur CSS de #cv-print-root (CvDocument.module.css: width: 210mm).
# 210mm = 793.7px a 96 DPI (reference CSS px, indep. de la resolution ecran).
A4_WIDTH_PX = 794

MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "png": "image/png",
    "jpeg": "image/jpeg",
}


class CvExportError(Exception):
    """Erreur metier liee a l'export du CV."""


class CvExportUnavailableError(CvExportError):
    """Le rendu (navigateur headless, frontend injoignable) a echoue."""


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug or "cv"


async def _render_via_browser(cv: Cv, user_id: int, fmt: str) -> bytes:
    """Charge /cv/{id}/print dans Chromium headless, authentifie par un
    cookie de session injecte directement (pas de requete HTTP separee pour
    transmettre un jeton : le cookie est celui deja utilise par le reste de
    l'application, voir api/deps.py)."""
    token = create_access_token(subject=str(user_id), expires_minutes=EXPORT_TOKEN_EXPIRE_MINUTES)
    url = "{0}/cv/{1}/print".format(settings.FRONTEND_BASE_URL, cv.id)

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                context = await browser.new_context(
                    # Hauteur volontairement petite : `body { min-height: 100vh }`
                    # (globals.css) forcerait sinon une capture "full_page"
                    # remplie de vide au-dela du CV reel, `vh` se calculant sur
                    # cette hauteur de viewport.
                    viewport={"width": A4_WIDTH_PX, "height": 100},
                    device_scale_factor=2,
                )
                await context.add_cookies(
                    [
                        {
                            "name": settings.AUTH_COOKIE_NAME,
                            "value": token,
                            "url": settings.FRONTEND_BASE_URL,
                            "secure": settings.AUTH_COOKIE_SECURE,
                        }
                    ]
                )
                page = await context.new_page()
                page.set_default_timeout(settings.CV_EXPORT_NAVIGATION_TIMEOUT_MS)
                await page.goto(url, wait_until="networkidle")
                # `data-cv-fit-status="done"` (pose par useFitToOnePage cote
                # frontend) signale que la reduction d'espacements/polices
                # necessaire pour tenir sur une page A4 est terminee. Attendre
                # uniquement #cv-print-root capturerait un etat intermediaire
                # encore en cours d'ajustement.
                await page.wait_for_selector('#cv-print-root[data-cv-fit-status="done"]')

                if fmt == "pdf":
                    await page.emulate_media(media="print")
                    return await page.pdf(format="A4", print_background=True)

                await page.emulate_media(media="screen")
                if fmt == "jpeg":
                    return await page.screenshot(type="jpeg", quality=90, full_page=True)
                return await page.screenshot(type="png", full_page=True)
            finally:
                await browser.close()
    except CvExportError:
        raise
    except Exception as exc:  # pragma: no cover - depend de l'environnement (navigateur, reseau)
        raise CvExportUnavailableError("Le rendu du CV a echoue.") from exc


def _run_in_proactor_loop(coro: Coroutine) -> bytes:
    """Execute `coro` dans une boucle asyncio dediee a ce thread.

    Sous Windows, uvicorn force une `WindowsSelectorEventLoopPolicy` des que
    `--reload` (ou plusieurs workers) est actif (voir
    `uvicorn/config.py::use_subprocess`) : necessaire a son mecanisme de
    rechargement, mais cette boucle ne sait pas creer de sous-processus
    (`NotImplementedError` dans `asyncio.base_events`), ce dont Playwright a
    besoin pour lancer Chromium. On instancie donc directement une
    `ProactorEventLoop` (en contournant la policy globale) dans un thread a
    part, la ou l'appelant tourne potentiellement sur la boucle Selector.
    """
    loop = asyncio.ProactorEventLoop() if sys.platform == "win32" else asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _format_period(start: Optional[date], end: Optional[date], is_current: bool) -> str:
    if not start and not end:
        return ""
    start_label = start.strftime("%m/%Y") if start else "?"
    end_label = "Présent" if is_current else (end.strftime("%m/%Y") if end else "?")
    return "{0} - {1}".format(start_label, end_label)


def _build_docx(cv: Cv) -> bytes:
    document = Document()

    full_name = " ".join(part for part in [cv.first_name, cv.last_name] if part) or cv.name
    document.add_heading(full_name, level=0)
    if cv.headline:
        document.add_paragraph(cv.headline)

    contact_bits = [part for part in [cv.email, cv.phone, cv.city, cv.country] if part]
    if contact_bits:
        document.add_paragraph(" · ".join(contact_bits))

    if cv.professional_summary:
        document.add_heading("Résumé", level=1)
        document.add_paragraph(cv.professional_summary)
    elif cv.professional_objective:
        document.add_heading("Objectif professionnel", level=1)
        document.add_paragraph(cv.professional_objective)

    if cv.experiences:
        document.add_heading("Expérience professionnelle", level=1)
        for exp in cv.experiences:
            document.add_heading("{0} — {1}".format(exp.job_title, exp.company), level=2)
            period = _format_period(exp.start_date, exp.end_date, exp.is_current)
            if period:
                document.add_paragraph(period)
            if exp.description:
                document.add_paragraph(exp.description)
            for mission in exp.missions or []:
                document.add_paragraph(mission, style="List Bullet")
            for achievement in exp.achievements or []:
                document.add_paragraph(achievement, style="List Bullet")

    if cv.education_entries:
        document.add_heading("Formation", level=1)
        for edu in cv.education_entries:
            document.add_heading("{0} — {1}".format(edu.degree, edu.institution), level=2)
            period = _format_period(edu.start_date, edu.end_date, edu.is_current)
            if period:
                document.add_paragraph(period)
            if edu.description:
                document.add_paragraph(edu.description)

    if cv.skills:
        document.add_heading("Compétences", level=1)
        document.add_paragraph(", ".join(skill.name for skill in cv.skills))

    if cv.languages:
        document.add_heading("Langues", level=1)
        for lang in cv.languages:
            label = "{0} — {1}".format(lang.name, lang.level) if lang.level else lang.name
            document.add_paragraph(label, style="List Bullet")

    if cv.certifications:
        document.add_heading("Certifications", level=1)
        for cert in cv.certifications:
            document.add_paragraph(cert.name, style="List Bullet")

    if cv.projects:
        document.add_heading("Projets", level=1)
        for project in cv.projects:
            document.add_heading(project.name, level=2)
            if project.description:
                document.add_paragraph(project.description)

    for section in cv.custom_sections:
        if not section.is_visible or not section.entries:
            continue
        document.add_heading(section.title, level=1)
        for entry in section.entries:
            if entry.title:
                document.add_heading(entry.title, level=2)
            if entry.description:
                document.add_paragraph(entry.description)

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


async def export_cv(cv: Cv, user_id: int, fmt: CvExportFormat) -> Tuple[bytes, str, str]:
    if fmt == "docx":
        content = _build_docx(cv)
    else:
        loop = asyncio.get_running_loop()
        content = await loop.run_in_executor(
            None, _run_in_proactor_loop, _render_via_browser(cv, user_id, fmt)
        )
    filename = "{0}.{1}".format(_slugify(cv.name), fmt)
    return content, MEDIA_TYPES[fmt], filename
