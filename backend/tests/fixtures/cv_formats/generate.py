"""Genere un CV fictif de 2 pages (deux colonnes) dans chaque format importable.

Aucune donnee personnelle reelle. Lancer depuis backend/ :
    venv\\Scripts\\python.exe tests\\fixtures\\cv_formats\\generate.py

Le .doc (Word 97-2003) est produit par conversion du .docx via Microsoft Word
(automation COM, Windows uniquement) ; il est versionne pour que les tests
n'aient pas besoin de Word. `cv_word_photo.doc` (non regenere ici) a ete produit de
la meme facon : un .docx contenant le portrait dessine de test_cv_photo_extraction.py.
"""

from __future__ import annotations

import io
import json
import random
import subprocess
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document
from docx.shared import Pt
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent
A4 = fitz.paper_rect("a4")
SIDEBAR = (36, 200)
MAIN = (220, 560)

NAME = "Yasmine Ben Salah"
HEADLINE = "Ingénieure logiciel backend Python"

SIDEBAR_SECTIONS = [
    ("CONTACT", [
        "yasmine.bensalah@example.test",
        "+216 20 123 456",
        "Tunis, Tunisie",
        "linkedin.com/in/yasmine-exemple",
        "github.com/yasmine-exemple",
    ]),
    ("COMPÉTENCES", [
        "Python, FastAPI, Django",
        "MongoDB, PostgreSQL, Redis",
        "Docker, Kubernetes, GitLab CI",
        "AWS (EC2, S3, Lambda)",
        "Tests : pytest, Locust",
        "Méthodes : Scrum, Kanban",
    ]),
    ("LANGUES", [
        "Arabe : langue maternelle",
        "Français : courant (C1)",
        "Anglais : professionnel (B2)",
    ]),
    ("CENTRES D'INTÉRÊT", [
        "Randonnée, photographie",
        "Bénévolat associatif",
    ]),
]

PAGE1_MAIN = [
    ("PROFIL", [
        "Ingénieure backend avec six ans d'expérience dans la conception d'API "
        "REST et de services de données à fort trafic. Habituée aux "
        "environnements cloud, à l'automatisation des déploiements et à "
        "l'encadrement de développeurs juniors.",
    ]),
    ("EXPÉRIENCE PROFESSIONNELLE", [
        "Lead développeuse backend - Société Exemple Tech, Tunis",
        "Mars 2022 - Aujourd'hui",
        "- Conception d'une plateforme de paiement traitant 2 millions de "
        "transactions par mois (FastAPI, MongoDB).",
        "- Réduction de 40 % du temps de réponse moyen grâce au cache Redis.",
        "- Encadrement d'une équipe de quatre développeurs.",
        "",
        "Développeuse Python - Agence Numérique Exemple, Sousse",
        "Septembre 2019 - Février 2022",
        "- Développement d'API Django pour des clients du e-commerce.",
        "- Mise en place de l'intégration continue avec GitLab CI.",
        "- Migration de trois applications vers Docker et Kubernetes.",
        "",
        "Stagiaire ingénieure - Laboratoire Exemple Data, Ariana",
        "Février 2019 - Juillet 2019",
        "- Projet de fin d'études : moteur de recommandation d'offres.",
    ]),
]

PAGE2_MAIN = [
    ("FORMATION", [
        "Diplôme d'ingénieur en génie logiciel",
        "École Nationale Exemple d'Ingénieurs, Tunis - 2016 - 2019",
        "",
        "Cycle préparatoire intégré (mathématiques - physique)",
        "Institut Préparatoire Exemple, Monastir - 2014 - 2016",
    ]),
    ("PROJETS", [
        "Outil d'analyse de logs open source",
        "- Agrégation et recherche plein texte de journaux applicatifs.",
        "- Technologies : Python, Elasticsearch, React.",
        "",
        "Application mobile de covoiturage étudiant",
        "- Prototype réalisé lors d'un hackathon (2e prix).",
    ]),
    ("CERTIFICATIONS", [
        "AWS Certified Developer - Associate (2023)",
        "Professional Scrum Master I (2021)",
    ]),
]

# Ancres verifiees par les tests : au moins une par page et par colonne.
ANCHORS_PAGE1 = ["Yasmine", "Société Exemple Tech", "FastAPI", "COMPÉTENCES"]
ANCHORS_PAGE2 = ["génie logiciel", "AWS Certified Developer", "covoiturage"]


def _write_column(page: fitz.Page, x_range, y: float, sections) -> float:
    x0, x1 = x_range
    for title, lines in sections:
        page.insert_text((x0, y), title, fontname="hebo", fontsize=11)
        y += 18
        for line in lines:
            if not line:
                y += 8
                continue
            rect = fitz.Rect(x0, y - 9, x1, y + 200)
            # insert_textbox renvoie la hauteur restante (negative si debordement).
            remaining = page.insert_textbox(rect, line, fontname="helv", fontsize=9.5)
            used = rect.height - remaining
            y += max(13.0, used + 2)
        y += 12
    return y


def build_native_pdf() -> bytes:
    doc = fitz.open()
    for page_number, main_sections in ((1, PAGE1_MAIN), (2, PAGE2_MAIN)):
        page = doc.new_page(width=A4.width, height=A4.height)
        page.draw_rect(fitz.Rect(0, 0, 210, A4.height), color=None, fill=(0.93, 0.95, 0.98))
        y = 60
        if page_number == 1:
            page.insert_text((MAIN[0], 60), NAME.upper(), fontname="hebo", fontsize=20)
            page.insert_text((MAIN[0], 82), HEADLINE, fontname="helv", fontsize=12)
            y = 120
            _write_column(page, SIDEBAR, 60, SIDEBAR_SECTIONS)
        else:
            page.insert_text((SIDEBAR[0], 60), "Page 2/2", fontname="helv", fontsize=9)
        _write_column(page, MAIN, y, main_sections)
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return data


def render_pages(pdf_bytes: bytes, dpi: int) -> list[Image.Image]:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        images = []
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, colorspace=fitz.csRGB, alpha=False)
            images.append(Image.frombytes("RGB", (pix.width, pix.height), pix.samples))
        return images


def _scanned(image: Image.Image, angle: float, seed: int) -> Image.Image:
    """Aspect "scanner" : leger biais, flou, bruit et teinte papier."""
    rng = random.Random(seed)
    image = image.rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(250, 249, 245))
    image = image.filter(ImageFilter.GaussianBlur(0.6))
    pixels = image.load()
    width, height = image.size
    for _ in range(width * height // 400):
        x, y = rng.randrange(width), rng.randrange(height)
        value = rng.randrange(120, 230)
        pixels[x, y] = (value, value, value)
    return image


def _jpeg_bytes(image: Image.Image, quality: int) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=quality)
    return buffer.getvalue()


def build_scanned_pdf(pages: list[Image.Image]) -> bytes:
    """PDF sans aucune couche texte : une image JPEG par page (comme un scanner)."""
    doc = fitz.open()
    for index, image in enumerate(pages):
        scanned = _scanned(image, angle=0.8 if index == 0 else -0.6, seed=index)
        page = doc.new_page(width=A4.width, height=A4.height)
        page.insert_image(page.rect, stream=_jpeg_bytes(scanned, 80))
    data = doc.tobytes(garbage=3, deflate=True)
    doc.close()
    return data


def build_mixed_pdf(native_pdf: bytes, scanned_pdf: bytes) -> bytes:
    """Page 1 native (texte), page 2 scannee (image) : exerce le routage par page."""
    out = fitz.open()
    with fitz.open(stream=native_pdf, filetype="pdf") as native, fitz.open(stream=scanned_pdf, filetype="pdf") as scan:
        out.insert_pdf(native, from_page=0, to_page=0)
        out.insert_pdf(scan, from_page=1, to_page=1)
    data = out.tobytes(garbage=3, deflate=True)
    out.close()
    return data


def build_dense_page() -> Image.Image:
    """Une seule page tres dense (~120 lignes, petite police), scannee : le cas lent de l'OCR local."""
    doc = fitz.open()
    page = doc.new_page(width=A4.width, height=A4.height)
    page.draw_rect(fitz.Rect(0, 0, 190, A4.height), color=None, fill=(0.93, 0.95, 0.98))
    page.insert_text((205, 40), NAME.upper(), fontname="hebo", fontsize=16)
    page.insert_text((205, 56), HEADLINE, fontname="helv", fontsize=10)

    def write(x: float, y: float, text: str, bold: bool = False) -> float:
        page.insert_text((x, y), text, fontname="hebo" if bold else "helv", fontsize=7.8)
        return y + 10.6

    y = 40.0
    for title, lines in SIDEBAR_SECTIONS * 3:
        y = write(24, y, title, bold=True)
        for line in lines:
            y = write(24, y, line[:34])
        y += 4
        if y > 800:
            break
    y = 76.0
    missions = [
        "- Conception d'API REST FastAPI et de services de donnees a fort trafic.",
        "- Modelisation MongoDB, index composes et analyse des requetes lentes.",
        "- Mise en place de tests pytest et de pipelines GitLab CI reproductibles.",
        "- Deploiement Docker et Kubernetes, supervision et gestion des incidents.",
        "- Encadrement de developpeurs juniors et revues de code hebdomadaires.",
    ]
    y = write(205, y, "EXPÉRIENCE PROFESSIONNELLE", bold=True)
    for index in range(13):
        y = write(205, y, f"Lead développeuse backend - Société Exemple Tech {index + 1}, Tunis", bold=True)
        y = write(205, y, f"Janvier {2024 - index} - Décembre {2024 - index}")
        for mission in missions:
            y = write(205, y, mission)
        y += 2
        if y > 815:
            break
    pixmap = page.get_pixmap(dpi=200, colorspace=fitz.csRGB, alpha=False)
    doc.close()
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    return _scanned(image, angle=0.5, seed=11)


def build_docx() -> bytes:
    document = Document()
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10)
    document.add_heading(NAME, level=0)
    document.add_paragraph(HEADLINE)
    # Mise en page deux colonnes par tableau, comme la majorite des modeles Word.
    table = document.add_table(rows=1, cols=2)
    left, right = table.rows[0].cells
    left.paragraphs[0].text = ""
    for title, lines in SIDEBAR_SECTIONS:
        left.add_paragraph().add_run(title).bold = True
        for line in lines:
            left.add_paragraph(line)
    right.paragraphs[0].text = ""
    for title, lines in PAGE1_MAIN + PAGE2_MAIN:
        right.add_paragraph().add_run(title).bold = True
        for line in lines:
            if line:
                right.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def convert_docx_to_doc(docx_path: Path, doc_path: Path) -> bool:
    """Word 97-2003 via automation COM de Microsoft Word (wdFormatDocument = 0)."""
    script = (
        "$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
        f"$d = $w.Documents.Open('{docx_path}'); $d.SaveAs2('{doc_path}', 0); "
        "$d.Close(); $w.Quit()"
    )
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return False
    return doc_path.exists()


def main() -> None:
    native = build_native_pdf()
    (ROOT / "cv_natif_2col.pdf").write_bytes(native)

    pages_200 = render_pages(native, dpi=200)
    scanned = build_scanned_pdf(pages_200)
    (ROOT / "cv_scanne.pdf").write_bytes(scanned)
    (ROOT / "cv_mixte.pdf").write_bytes(build_mixed_pdf(native, scanned))

    page1 = pages_200[0]
    # Photo de smartphone : biais plus marque, compression JPEG forte.
    photo = _scanned(page1.resize((1240, 1754)), angle=2.5, seed=7)
    (ROOT / "cv_photo.jpg").write_bytes(_jpeg_bytes(photo, 75))
    (ROOT / "cv_scan.jpeg").write_bytes(_jpeg_bytes(_scanned(page1, angle=-1.0, seed=3), 85))
    # Capture d'ecran : nette, resolution ecran (~120 DPI).
    render_pages(native, dpi=120)[0].save(ROOT / "cv_capture.png", optimize=True)
    build_dense_page().convert("L").save(ROOT / "cv_dense.png", optimize=True)

    docx_bytes = build_docx()
    docx_path = ROOT / "cv_word.docx"
    docx_path.write_bytes(docx_bytes)
    doc_path = ROOT / "cv_word.doc"
    if not doc_path.exists() and not convert_docx_to_doc(docx_path, doc_path):
        print("cv_word.doc non regenere (Microsoft Word indisponible) : fichier versionne conserve.")

    manifest = {
        "generated": True,
        "contains_personal_data": False,
        "anchors_page1": ANCHORS_PAGE1,
        "anchors_page2": ANCHORS_PAGE2,
        "fixtures": {
            "cv_natif_2col.pdf": {"pages": 2, "kind": "pdf_native"},
            "cv_scanne.pdf": {"pages": 2, "kind": "pdf_scanned"},
            "cv_mixte.pdf": {"pages": 2, "kind": "pdf_mixed"},
            "cv_word.docx": {"pages": 2, "kind": "docx"},
            "cv_word.doc": {"pages": 2, "kind": "doc"},
            "cv_photo.jpg": {"pages": 1, "kind": "image"},
            "cv_scan.jpeg": {"pages": 1, "kind": "image"},
            "cv_capture.png": {"pages": 1, "kind": "image"},
            "cv_dense.png": {"pages": 1, "kind": "image"},
        },
    }
    (ROOT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
