"""Export du CV en PDF/PNG/JPEG ou DOCX - toujours sur UNE page A4.

Regle produit non negociable : quel que soit le format du fichier importe
(PDF, DOCX, JPG, JPEG, PNG) et quel que soit son nombre de pages d'origine,
le CV genere tient sur une seule page A4 portrait. Le format d'entree n'a
aucune influence sur la pagination de sortie - il ne sert qu'a EXTRAIRE le
contenu (voir cv_import_service.py), jamais a reproduire une mise en page.

PDF/PNG/JPEG partagent un seul mecanisme : un navigateur headless
(Playwright) charge la page d'impression du frontend (/cv/{id}/print, qui
rend `CvDocument` - le meme composant que l'apercu affiche a l'ecran) et en
capture le rendu. Fidelite visuelle garantie par construction : aucun
template HTML/CSS n'est duplique cote backend, et les trois formats sortent
du MEME moteur de mise en page.

Deux garde-fous s'enchainent pour la regle "une page" :

1. Cote frontend, `useFitToOnePage` epuise une echelle d'optimisation
   (structure/colonnes -> espaces internes -> interligne -> typographie ->
   marges exterieures -> zoom borne, voir fitLadder.ts) sans jamais masquer
   ni tronquer de contenu.
2. Ici, une VALIDATION APRES RENDU : le fichier reellement produit est
   inspecte (comptage des pages du PDF via pypdf, signal de debordement pose
   par le moteur de fit), et le rendu est relance avec des planchers
   d'optimisation relaches (`?fitPass=N`) tant qu'il n'est pas conforme. Un
   HTML qui "a l'air" de tenir ne suffit pas.

Si l'echelle est epuisee et que le contenu ne tient toujours pas de facon
LISIBLE, l'export echoue explicitement (`CvExportTooLongError`) plutot que de
livrer un fichier de 2 pages ou un CV rogne : reduire encore reviendrait a
masquer du contenu, ce que la regle interdit. La suite est alors du ressort
de l'allegement editorial du CV, pas du moteur de rendu.

Les captures PNG/JPEG sont cadrees sur un canvas A4 exact (ratio 1:1.414, ~300
DPI) et non en "pleine page" : une capture pleine page produirait une image
verticale a la hauteur naturelle du document, sans rapport avec une feuille.

DOCX ne peut pas venir de cette meme capture (un .docx est un document
structure, pas une image) : il est construit a partir des donnees du CV via
python-docx, avec une geometrie A4 explicite, les memes marges que le
template web, aucun saut de page, et une densite typographique choisie par
estimation de hauteur pour viser une page (voir `_docx_scale_for`). Limite
assumee : python-docx ne pagine pas (c'est Word qui le fait a l'ouverture),
donc cette cible repose sur une estimation, la ou PDF/PNG/JPEG sont valides
sur le fichier reel.
"""

import asyncio
import io
import logging
import math
import re
import sys
import unicodedata
from datetime import date
from typing import Coroutine, List, Literal, Optional, Tuple

import pypdf
from docx import Document
from docx.enum.text import WD_LINE_SPACING
from docx.shared import Mm, Pt, RGBColor
from playwright.async_api import async_playwright

from app.core.config import settings
from app.core.security import create_access_token
from app.models_mongo.cv import Cv

logger = logging.getLogger(__name__)

CvExportFormat = Literal["pdf", "docx", "png", "jpeg"]

# Jeton volontairement tres court : sert uniquement a authentifier le
# navigateur headless le temps de charger une page, jamais transmis au
# candidat ni journalise.
EXPORT_TOKEN_EXPIRE_MINUTES = 2

# Geometrie A4 en px CSS de reference (96 DPI), miroir de
# frontend/utils/pageDimensions.ts et de #cv-print-root (width: 210mm).
CSS_DPI = 96
A4_WIDTH_MM = 210
A4_HEIGHT_MM = 297
A4_WIDTH_PX = round(A4_WIDTH_MM * CSS_DPI / 25.4)  # 794
A4_HEIGHT_PX = round(A4_HEIGHT_MM * CSS_DPI / 25.4)  # 1123

# Resolution des exports image : 300 DPI donne ~2481 x 3509 px, soit le ratio
# A4 (1:1.414) a la definition d'impression usuelle. Le ratio, lui, est
# garanti par construction (le cadrage capture exactement A4_WIDTH_PX x
# A4_HEIGHT_PX), independamment de cette valeur.
IMAGE_EXPORT_DPI = 300
IMAGE_DEVICE_SCALE_FACTOR = IMAGE_EXPORT_DPI / CSS_DPI

# Nombre de rendus de rattrapage au-dela du rendu nominal, quand la validation
# post-rendu detecte plus d'une page. MIROIR de MAX_FIT_PASSES dans
# frontend/components/cv-preview/fitLadder.ts : au-dela, le frontend borne de
# toute facon `fitPass` et rendrait deux fois la meme chose.
MAX_FIT_PASSES = 2

# Marge de securite sous la hauteur A4 pour l'estimation DOCX (arrondis de
# metriques de police cote Word), meme role que TARGET_HEIGHT_PX cote frontend.
DOCX_SAFETY_RATIO = 0.97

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


class CvExportTooLongError(CvExportError):
    """Le contenu ne tient pas sur une page A4 de facon lisible.

    Levee seulement apres avoir epuise toute l'echelle d'optimisation ET les
    passes de rattrapage : a ce stade, seul un allegement du CONTENU peut
    resoudre le probleme. On prefere le dire au candidat plutot que livrer un
    PDF de deux pages (regle "une page") ou un CV rogne (regle "ne jamais
    masquer de contenu").
    """


def _slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug or "cv"


def pdf_page_count(content: bytes) -> int:
    """Nombre de pages du PDF produit.

    C'est LA verification qui distingue "le HTML a l'air de tenir" de "le
    fichier livre tient" : le moteur de fit mesure une hauteur DOM a l'ecran,
    Chromium pagine ensuite avec ses propres metriques d'impression, et un
    ecart de quelques dixiemes de millimetre suffit a produire une seconde
    page quasi vide.
    """
    return len(pypdf.PdfReader(io.BytesIO(content)).pages)


async def _capture(page, fmt: str) -> bytes:
    """Capture le rendu deja ajuste de `page` dans le format demande."""
    if fmt == "pdf":
        await page.emulate_media(media="print")
        # `document.fonts.ready` a deja ete attendu cote frontend
        # (useFitToOnePage) AVANT ce changement de media - mais en media
        # "print", Chromium peut re-resoudre les polices (cascade @font-face,
        # `font-family` calcule) sans necessairement reutiliser le meme etat
        # de chargement. Sans ce second wait, un CV exporte a deja embarque
        # Times New Roman (police de repli ultime du moteur PDF) au lieu des
        # polices next/font pourtant chargees a l'ecran - constate sur un
        # export reel, voir plan_modelcv.md.
        await page.evaluate("document.fonts.ready")
        return await page.pdf(format="A4", print_background=True)

    # Images : cadrage sur un canvas A4 exact plutot qu'une capture
    # `full_page`. `full_page` suit la hauteur naturelle du document et
    # produisait donc une image verticale "a derouler" - jamais une page.
    # L'attribut est pose APRES l'ajustement : les regles associees
    # (globals.css) forcent `height: 297mm` sur #cv-print-root, ce qui
    # fausserait la mesure de debordement si elles s'appliquaient pendant le
    # calcul. Elles ne changent que le CADRAGE, jamais la mise en page.
    await page.emulate_media(media="screen")
    await page.evaluate("document.documentElement.setAttribute('data-cv-export', 'image')")
    clip = {"x": 0, "y": 0, "width": A4_WIDTH_PX, "height": A4_HEIGHT_PX}
    if fmt == "jpeg":
        return await page.screenshot(type="jpeg", quality=90, clip=clip)
    return await page.screenshot(type="png", clip=clip)


async def _render_pass(page, url: str, fit_pass: int, fmt: str) -> Tuple[bytes, int, bool]:
    """Un rendu complet : navigation, attente de l'ajustement, capture, mesure.

    Retourne (contenu, nombre de pages, debordement residuel).
    """
    await page.goto("{0}?fitPass={1}".format(url, fit_pass), wait_until="networkidle")
    # Le media est reinitialise a chaque passe : `emulate_media("print")` de
    # la capture precedente persiste sur la page, et l'ajustement doit etre
    # mesure dans les memes conditions a chaque tour.
    await page.emulate_media(media="screen")
    await page.evaluate("document.documentElement.removeAttribute('data-cv-export')")
    # `data-cv-fit-status="done"` (pose par useFitToOnePage cote frontend)
    # signale que l'echelle d'optimisation necessaire pour tenir sur une page
    # A4 est terminee. Attendre uniquement #cv-print-root capturerait un etat
    # intermediaire encore en cours d'ajustement.
    await page.wait_for_selector('#cv-print-root[data-cv-fit-status="done"]')

    # `data-cv-fit-overflow` : le moteur de fit a atteint tous ses planchers
    # sans que le contenu tienne. Aucun contenu n'est masque pour autant, le
    # CV deborde visiblement - c'est precisement ce qu'il ne faut pas livrer.
    overflowing = await page.evaluate(
        "() => document.querySelector('#cv-print-root')?.hasAttribute('data-cv-fit-overflow') ?? false"
    )
    content = await _capture(page, fmt)
    # Pour PNG/JPEG, le cadrage garantit une page A4 unique par construction :
    # seul le debordement residuel peut invalider le rendu.
    pages = pdf_page_count(content) if fmt == "pdf" else 1
    return content, pages, bool(overflowing)


async def _render_via_browser(cv: Cv, user_id: int, fmt: str) -> bytes:
    """Charge /cv/{id}/print dans Chromium headless, authentifie par un
    cookie de session injecte directement (pas de requete HTTP separee pour
    transmettre un jeton : le cookie est celui deja utilise par le reste de
    l'application, voir api/deps.py).

    BOUCLE DE CORRECTION : le fichier produit est valide (une seule page, pas
    de debordement residuel) avant d'etre retourne. S'il ne l'est pas, le
    rendu est relance avec `fitPass` incremente, ce qui relache les planchers
    de l'echelle d'optimisation cote frontend. Le navigateur est ouvert UNE
    fois pour toutes les passes : son lancement domine largement le cout d'une
    navigation supplementaire.
    """
    token = create_access_token(subject=str(user_id), expires_minutes=EXPORT_TOKEN_EXPIRE_MINUTES)
    url = "{0}/cv/{1}/print".format(settings.FRONTEND_BASE_URL, cv.id)

    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                context = await browser.new_context(
                    # Viewport a la taille exacte d'une page A4 : necessaire au
                    # cadrage des exports image (la zone capturee doit tenir
                    # dans le viewport) et coherent avec la largeur de
                    # #cv-print-root pour le PDF. `body { min-height: 100vh }`
                    # (globals.css) ne pose plus de probleme depuis que les
                    # captures sont cadrees et non "full_page".
                    viewport={"width": A4_WIDTH_PX, "height": A4_HEIGHT_PX},
                    device_scale_factor=IMAGE_DEVICE_SCALE_FACTOR if fmt in ("png", "jpeg") else 2,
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

                for fit_pass in range(MAX_FIT_PASSES + 1):
                    content, pages, overflowing = await _render_pass(page, url, fit_pass, fmt)
                    if pages == 1 and not overflowing:
                        return content
                    logger.info(
                        "cv_export retry cv_id=%s fmt=%s fit_pass=%d pages=%d overflow=%s",
                        cv.id,
                        fmt,
                        fit_pass,
                        pages,
                        overflowing,
                    )

                raise CvExportTooLongError(
                    "Le contenu du CV ne tient pas sur une page A4 sans devenir illisible."
                )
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


# --- DOCX : projection du contenu, puis rendu ------------------------------
#
# Le contenu est d'abord projete en une liste de blocs (`_Block`) INDEPENDANTE
# de toute mise en forme, puis rendu avec une densite choisie par estimation
# de hauteur. Cette separation est ce qui permet de viser une page : on ne
# peut pas decider d'une densite avant de connaitre le volume, et on ne veut
# pas construire le document plusieurs fois.

# (kind, texte) - `kind` designe un role, pas un style Word fige.
_Block = Tuple[str, str]


def _write_summary(blocks: List[_Block], cv: Cv) -> None:
    if cv.professional_summary:
        blocks.append(("h1", "Résumé"))
        blocks.append(("body", cv.professional_summary))
    elif cv.professional_objective:
        blocks.append(("h1", "Objectif professionnel"))
        blocks.append(("body", cv.professional_objective))


def _write_experiences(blocks: List[_Block], cv: Cv) -> None:
    if not cv.experiences:
        return
    blocks.append(("h1", "Expérience professionnelle"))
    for exp in cv.experiences:
        blocks.append(("h2", "{0} — {1}".format(exp.job_title, exp.company)))
        period = _format_period(exp.start_date, exp.end_date, exp.is_current)
        if period:
            blocks.append(("meta", period))
        if exp.description:
            blocks.append(("description", _clamp_description(exp.description)))
        for mission in exp.missions or []:
            blocks.append(("bullet", mission))
        for achievement in exp.achievements or []:
            blocks.append(("bullet", achievement))


def _write_education(blocks: List[_Block], cv: Cv) -> None:
    if not cv.education_entries:
        return
    blocks.append(("h1", "Formation"))
    for edu in cv.education_entries:
        blocks.append(("h2", "{0} — {1}".format(edu.degree, edu.institution)))
        period = _format_period(edu.start_date, edu.end_date, edu.is_current)
        if period:
            blocks.append(("meta", period))
        if edu.description:
            blocks.append(("description", _clamp_description(edu.description)))


def _write_skills(blocks: List[_Block], cv: Cv) -> None:
    if not cv.skills:
        return
    blocks.append(("h1", "Compétences"))
    blocks.append(("body", ", ".join(skill.name for skill in cv.skills)))


def _write_languages(blocks: List[_Block], cv: Cv) -> None:
    if not cv.languages:
        return
    blocks.append(("h1", "Langues"))
    # Une seule ligne separee par des puces typographiques plutot qu'une puce
    # Word par langue : meme information, une fraction de la hauteur - et
    # coherent avec le rendu web, ou les langues sont deja sur une ligne
    # (PreviewLanguages).
    blocks.append(
        (
            "body",
            "  ·  ".join(
                "{0} — {1}".format(lang.name, lang.level) if lang.level else lang.name
                for lang in cv.languages
            ),
        )
    )


def _write_certifications(blocks: List[_Block], cv: Cv) -> None:
    if not cv.certifications:
        return
    blocks.append(("h1", "Certifications"))
    for cert in cv.certifications:
        blocks.append(("bullet", cert.name))


def _write_projects(blocks: List[_Block], cv: Cv) -> None:
    if not cv.projects:
        return
    blocks.append(("h1", "Projets"))
    for project in cv.projects:
        blocks.append(("h2", project.name))
        if project.description:
            blocks.append(("description", _clamp_description(project.description)))


def _write_custom_sections(blocks: List[_Block], cv: Cv) -> None:
    for section in cv.custom_sections:
        if not section.is_visible or not section.entries:
            continue
        blocks.append(("h1", section.title))
        for entry in section.entries:
            if entry.title:
                blocks.append(("h2", entry.title))
            if entry.description:
                blocks.append(("body", entry.description))


# Une seule fonction par cle canonique de `CvSectionKey` (app/schemas/cv.py) :
# c'est la meme projection que `visibleSectionOrder` cote frontend
# (sectionRenderer.tsx), pour que le DOCX respecte l'ordre et le masquage
# choisis dans le panneau de mise en forme au lieu d'un ordre fixe (cf. M22).
# "custom" reste hors de cette table : ses sous-sections ont chacune leur
# propre `is_visible`, deja gere par `_write_custom_sections`.
_SECTION_WRITERS = {
    "summary": _write_summary,
    "experiences": _write_experiences,
    "education": _write_education,
    "skills": _write_skills,
    "languages": _write_languages,
    "certifications": _write_certifications,
    "projects": _write_projects,
}


# Marges reprises telles quelles du template web (CvDocument.module.css :
# padding 20mm vertical / 18mm horizontal) : le DOCX doit avoir la meme
# respiration que le PDF, pas les marges par defaut de Word (25.4mm partout).
DOCX_MARGIN_TOP_MM = 20
DOCX_MARGIN_SIDE_MM = 18

# Metriques nominales par role : (taille pt, gras, espace avant pt, espace
# apres pt). Elles sont multipliees par le facteur de densite retenu.
_DOCX_METRICS = {
    "title": (20.0, True, 0.0, 2.0),
    "subtitle": (11.0, False, 0.0, 2.0),
    "contact": (9.0, False, 0.0, 8.0),
    "h1": (11.5, True, 8.0, 3.0),
    "h2": (10.0, True, 5.0, 1.0),
    "meta": (8.5, False, 0.0, 1.0),
    "body": (9.5, False, 0.0, 3.0),
    "bullet": (9.5, False, 0.0, 1.5),
    # Memes metriques que "body" : kind distinct pour que le clamp 2 lignes
    # (voir _clamp_description) ne cible QUE les descriptions Experience/
    # Formation/Projet, jamais le resume/objectif ni les autres blocs "body"
    # (competences, langues) qui n'ont pas cette contrainte cote web non plus
    # (PreviewShared.module.css .entryDescription est le seul a porter
    # -webkit-line-clamp).
    "description": (9.5, False, 0.0, 3.0),
}

_DOCX_LINE_SPACING = 1.15
# Largeur moyenne d'un caractere en fraction de la taille de police, pour une
# police proportionnelle type Calibri. Sert uniquement a estimer le nombre de
# lignes d'un paragraphe : une valeur approchee suffit, la marge de securite
# (DOCX_SAFETY_RATIO) absorbe l'imprecision.
_DOCX_AVG_CHAR_WIDTH_RATIO = 0.48
# Retrait des puces, retire de la largeur utile pour ces paragraphes.
_DOCX_BULLET_INDENT_MM = 6

# Paliers de densite, du plus aere au plus dense. Meme logique que l'echelle
# cote web : on retient LE PREMIER qui tient, jamais directement le plus
# petit - un CV court garde une mise en forme normale.
_DOCX_SCALES = (1.0, 0.95, 0.9, 0.85, 0.8, 0.75, 0.7)

# Miroir de DESCRIPTION_LINE_LIMIT (frontend/utils/descriptionLimits.ts) et du
# -webkit-line-clamp:2 sur .entryDescription (PreviewShared.module.css) :
# meme regle produit pour Experience/Formation/Projet, deux moteurs de rendu
# qui ne partagent aucun code.
DESCRIPTION_LINE_LIMIT = 2


def _clamp_description(text: Optional[str]) -> Optional[str]:
    """Tronque une description Experience/Formation/Projet a
    DESCRIPTION_LINE_LIMIT lignes visibles, estimees a la taille NOMINALE
    (scale=1.0, la police la plus grande donc l'estimation la plus stricte) :
    `_docx_scale_for` ne fait que RETRECIR la police ensuite, un texte qui
    tient a scale=1.0 tient donc aussi a tout scale plus dense.

    Compte les sauts de ligne explicites paragraphe par paragraphe, comme
    `_docx_block_height_pt` juste au-dessus : un budget de caracteres global
    laisserait passer sans coupe un texte en 2 paragraphes courts qui, une
    fois chacun renvoye a la ligne, occupe deja 3 lignes visibles ou plus.
    Coupe sur une frontiere de mot (jamais en plein mot) et le signale par
    une ellipse plutot que de couper silencieusement.
    """
    if not text:
        return text
    size_pt, _bold, _before, _after = _DOCX_METRICS["description"]
    usable_width_mm = A4_WIDTH_MM - 2 * DOCX_MARGIN_SIDE_MM
    char_width_mm = size_pt * _DOCX_AVG_CHAR_WIDTH_RATIO * 25.4 / 72
    chars_per_line = max(1, int(usable_width_mm / char_width_mm))

    lines_used = 0
    kept_paragraphs: List[str] = []
    for paragraph in text.split("\n"):
        remaining_lines = DESCRIPTION_LINE_LIMIT - lines_used
        if remaining_lines <= 0:
            break
        paragraph_lines = max(1, math.ceil(len(paragraph) / chars_per_line))
        if paragraph_lines <= remaining_lines:
            kept_paragraphs.append(paragraph)
            lines_used += paragraph_lines
            continue
        budget = remaining_lines * chars_per_line
        cut = paragraph[:budget]
        last_space = cut.rfind(" ")
        if last_space > 0:
            cut = cut[:last_space]
        kept_paragraphs.append(cut.rstrip() + "…")
        lines_used = DESCRIPTION_LINE_LIMIT
        break

    return "\n".join(kept_paragraphs)


def _docx_block_height_pt(kind: str, text: str, scale: float, usable_width_mm: float) -> float:
    """Hauteur estimee d'un bloc rendu a la densite `scale`, en points."""
    size_pt, _bold, before_pt, after_pt = _DOCX_METRICS[kind]
    size_pt *= scale
    width_mm = usable_width_mm - (_DOCX_BULLET_INDENT_MM if kind == "bullet" else 0)
    char_width_mm = size_pt * _DOCX_AVG_CHAR_WIDTH_RATIO * 25.4 / 72
    chars_per_line = max(1, int(width_mm / char_width_mm))
    # Les sauts de ligne explicites forcent une nouvelle ligne quel que soit
    # le remplissage : les compter separement evite de sous-estimer une
    # description saisie en plusieurs paragraphes.
    lines = sum(max(1, math.ceil(len(part) / chars_per_line)) for part in (text or "").split("\n"))
    return lines * size_pt * _DOCX_LINE_SPACING + (before_pt + after_pt) * scale


def _docx_scale_for(blocks: List[_Block]) -> float:
    """Plus grande densite de `_DOCX_SCALES` dont la hauteur estimee tient sur
    une page A4.

    Estimation, pas mesure : python-docx ne pagine pas (c'est Word qui le fait
    a l'ouverture). Contrairement au PDF, il n'y a donc pas de validation sur
    le fichier produit - une garantie stricte demanderait un moteur de mise en
    page reel (rendu headless LibreOffice). Le plancher de la liste est
    retourne si meme lui ne suffit pas : mieux vaut un DOCX dense qu'un DOCX
    aere qui deborde, et aucun contenu n'est retire dans les deux cas.
    """
    usable_width_mm = A4_WIDTH_MM - 2 * DOCX_MARGIN_SIDE_MM
    budget_pt = (A4_HEIGHT_MM - 2 * DOCX_MARGIN_TOP_MM) * 72 / 25.4 * DOCX_SAFETY_RATIO
    for scale in _DOCX_SCALES:
        total = sum(_docx_block_height_pt(kind, text, scale, usable_width_mm) for kind, text in blocks)
        if total <= budget_pt:
            return scale
    return _DOCX_SCALES[-1]


def _apply_a4_page_setup(document: Document) -> None:
    """Geometrie A4 portrait explicite + marges du template web.

    Indispensable a la regle "une page" : les valeurs par defaut de
    python-docx sont Letter (8.5x11in) avec 1in de marge partout - un document
    cale pour A4 y deborde, et la page elle-meme n'est pas celle attendue.
    """
    for section in document.sections:
        section.page_width = Mm(A4_WIDTH_MM)
        section.page_height = Mm(A4_HEIGHT_MM)
        section.top_margin = Mm(DOCX_MARGIN_TOP_MM)
        section.bottom_margin = Mm(DOCX_MARGIN_TOP_MM)
        section.left_margin = Mm(DOCX_MARGIN_SIDE_MM)
        section.right_margin = Mm(DOCX_MARGIN_SIDE_MM)
        # En-tete/pied a zero : leur hauteur par defaut s'ajoute a celle du
        # corps a l'impression et peut suffire a pousser une seconde page,
        # alors qu'ils sont vides.
        section.header_distance = Mm(0)
        section.footer_distance = Mm(0)


# Role -> style Word. Les titres restent de vrais styles Heading (structure
# du document conservee pour Word, les lecteurs d'ecran et les ATS), mais
# TOUTES leurs metriques sont ecrasees ci-dessous : les styles Heading
# portent par defaut des espacements genereux, une couleur bleue et un
# `keep_with_next` qui peut a lui seul pousser un titre sur une page suivante.
_DOCX_STYLES = {
    "title": "Title",
    "h1": "Heading 1",
    "h2": "Heading 2",
    "bullet": "List Bullet",
}

_DOCX_HEADING_COLOR = RGBColor(0x1C, 0x1B, 0x17)
_DOCX_MUTED_COLOR = RGBColor(0x5A, 0x5A, 0x5A)


def _render_docx_block(document: Document, kind: str, text: str, scale: float) -> None:
    """Ajoute un bloc au document a la densite `scale`.

    Chaque metrique (taille, espacements, interligne, sauts) est posee
    explicitement plutot que laissee au style Word : c'est la condition pour
    que la hauteur rendue corresponde a celle estimee par `_docx_scale_for`,
    et donc pour que la cible d'une page ait un sens.
    """
    size_pt, bold, before_pt, after_pt = _DOCX_METRICS[kind]
    paragraph = document.add_paragraph(style=_DOCX_STYLES.get(kind))
    run = paragraph.add_run(text)
    run.bold = bold
    run.font.size = Pt(size_pt * scale)
    if kind in ("meta", "contact"):
        run.font.color.rgb = _DOCX_MUTED_COLOR
    elif kind in ("title", "h1", "h2"):
        run.font.color.rgb = _DOCX_HEADING_COLOR

    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(before_pt * scale)
    fmt.space_after = Pt(after_pt * scale)
    fmt.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    fmt.line_spacing = _DOCX_LINE_SPACING
    # Aucun saut de page parasite : ni avant le paragraphe, ni impose par un
    # veuve/orphelin ou un "garder avec le suivant" herite d'un style.
    fmt.page_break_before = False
    fmt.keep_with_next = False
    fmt.widow_control = False


def _collect_docx_blocks(cv: Cv) -> List[_Block]:
    """Projette le CV en blocs, dans l'ordre et avec le masquage choisis."""
    blocks: List[_Block] = []

    full_name = " ".join(part for part in [cv.first_name, cv.last_name] if part) or cv.name
    blocks.append(("title", full_name))
    if cv.headline:
        blocks.append(("subtitle", cv.headline))

    contact_bits = [part for part in [cv.email, cv.phone, cv.city, cv.country] if part]
    if contact_bits:
        blocks.append(("contact", "  ·  ".join(contact_bits)))

    hidden = set(cv.hidden_sections or [])
    # CV anterieurs a l'introduction de `sections_order` : retombe sur l'ordre
    # canonique plutot que de faire disparaitre des sections non couvertes.
    order = cv.sections_order or list(_SECTION_WRITERS.keys()) + ["custom"]
    for key in order:
        if key in hidden:
            continue
        if key == "custom":
            _write_custom_sections(blocks, cv)
            continue
        writer = _SECTION_WRITERS.get(key)
        if writer is not None:
            writer(blocks, cv)

    return blocks


def _build_docx(cv: Cv) -> bytes:
    blocks = _collect_docx_blocks(cv)
    scale = _docx_scale_for(blocks)

    document = Document()
    _apply_a4_page_setup(document)
    for kind, text in blocks:
        _render_docx_block(document, kind, text, scale)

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
