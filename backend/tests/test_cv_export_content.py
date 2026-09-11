"""Tests de l'export DOCX : visibilite et ordre des sections (voir M22 /
§14.6 du plan de refonte "Choix des modeles CV").

Le DOCX ne passe pas par Playwright (voir docstring de cv_export_service.py) :
ces tests appellent directement l'endpoint HTTP et relisent le fichier
produit avec python-docx, sans navigateur.
"""

import io

import pypdf
from docx import Document
from docx.shared import Mm

from app.services import cv_export_service

SECOND_USER_PAYLOAD = {
    "full_name": "Autre Personne",
    "email": "autre-export@example.com",
    "password": "MotDePasse123",
    "password_confirm": "MotDePasse123",
    "accept_terms": True,
}


def _register_and_login(client, payload):
    client.post("/api/auth/register", json=payload)
    client.post("/api/auth/login", json={"email": payload["email"], "password": payload["password"]})


def _create_cv(client) -> int:
    return client.post("/api/cv", json={}).json()["id"]


def _fill_minimal_content(client, cv_id: int) -> None:
    """Une entree par section canonique testee (experiences, education,
    summary), pour distinguer "section masquee" de "section vide"."""
    client.patch(
        "/api/cv/{0}".format(cv_id),
        json={"professional_summary": "Résumé de test."},
    )
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[{"job_title": "Ingénieure", "company": "Acme"}],
    )
    client.put(
        "/api/cv/{0}/education".format(cv_id),
        json=[{"degree": "Master", "institution": "Université de Test"}],
    )


def _export_docx(client, cv_id: int) -> Document:
    response = client.get("/api/cv/{0}/export".format(cv_id), params={"format": "docx"})
    assert response.status_code == 200
    return Document(io.BytesIO(response.content))


def _heading_texts(document: Document) -> list:
    return [p.text for p in document.paragraphs if p.style.name.startswith("Heading") or p.style.name == "Title"]


def test_docx_export_contains_all_sections_by_default(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)

    document = _export_docx(client, cv_id)
    headings = _heading_texts(document)

    assert "Résumé" in headings
    assert "Expérience professionnelle" in headings
    assert "Formation" in headings


def test_docx_export_omits_a_hidden_section(client, valid_payload):
    """Coeur de M22 : une section masquee dans le panneau de mise en forme ne
    doit pas ressortir dans le Word, meme si son contenu existe toujours."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)
    client.patch("/api/cv/{0}/style".format(cv_id), json={"hidden_sections": ["experiences"]})

    document = _export_docx(client, cv_id)
    headings = _heading_texts(document)

    assert "Expérience professionnelle" not in headings
    # Les sections non masquees restent presentes : ce n'est pas un export
    # DOCX vide, seule la section ciblee disparait.
    assert "Résumé" in headings
    assert "Formation" in headings


def test_docx_export_follows_the_chosen_sections_order(client, valid_payload):
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)
    client.patch(
        "/api/cv/{0}/style".format(cv_id),
        json={"sections_order": ["education", "experiences", "summary", "skills", "languages", "certifications", "projects", "custom"]},
    )

    document = _export_docx(client, cv_id)
    headings = _heading_texts(document)

    assert headings.index("Formation") < headings.index("Expérience professionnelle")
    assert headings.index("Expérience professionnelle") < headings.index("Résumé")


def test_docx_export_of_a_legacy_cv_without_sections_order_still_includes_every_section(client, db_session, valid_payload):
    """CV anterieur a l'introduction de `sections_order`/`hidden_sections` :
    aucune des deux cles n'existe en base, l'export ne doit pas se vider."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)
    db_session.cvs.update_one(
        {"_id": cv_id}, {"$unset": {"sections_order": "", "hidden_sections": ""}}
    )

    document = _export_docx(client, cv_id)
    headings = _heading_texts(document)

    assert "Résumé" in headings
    assert "Expérience professionnelle" in headings
    assert "Formation" in headings


# --- Regle "une seule page A4" ---------------------------------------------
#
# Le format du fichier IMPORTE (PDF, DOCX, JPG, JPEG, PNG) n'influence jamais
# la pagination de sortie : tous alimentent le meme jeu de donnees normalisees
# (cv_import_service) et le meme moteur de mise en page. Ces tests fixent la
# partie de la garantie verifiable sans navigateur.


def _dense_blocks(experiences: int = 8) -> list:
    """Blocs d'un CV nettement trop volumineux pour une page a densite normale."""
    blocks = [
        ("title", "Chahine Mansouri"),
        ("subtitle", "Ingénieur logiciel"),
        ("contact", "chahine@example.com  ·  56789456  ·  Kasserine, Tunisie"),
    ]
    for index in range(experiences):
        blocks.append(("h2", "Poste {0} — Entreprise {0}".format(index)))
        blocks.append(("meta", "01/2020 - 01/2022"))
        blocks.append(("body", "Description détaillée de la mission occupée. " * 3))
        blocks.extend(("bullet", "Réalisation mesurable {0} avec impact chiffré.".format(n)) for n in range(4))
    return blocks


# OOXML stocke les dimensions de page en twips (1/1440 pouce) : une valeur en
# millimetres est arrondie au twip le plus proche a l'ecriture, donc relue a
# +/- 1 twip. Comparer a l'EMU exact echouerait sur cet arrondi seul.
_ONE_TWIP_EMU = 635


def _assert_mm(actual_emu: int, expected_mm: float) -> None:
    assert abs(actual_emu - Mm(expected_mm)) <= _ONE_TWIP_EMU


def test_docx_export_uses_an_a4_portrait_page_with_the_web_template_margins(client, valid_payload):
    """Les marges par defaut de python-docx sont d'un pouce (25.4mm) : sans ce
    reglage, le DOCX n'a ni la geometrie ni la respiration du template web, et
    un contenu cale pour A4 deborde."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)

    section = _export_docx(client, cv_id).sections[0]

    _assert_mm(section.page_width, cv_export_service.A4_WIDTH_MM)
    _assert_mm(section.page_height, cv_export_service.A4_HEIGHT_MM)
    assert section.page_height > section.page_width  # portrait
    # Memes marges que #cv-print-root (CvDocument.module.css).
    _assert_mm(section.top_margin, cv_export_service.DOCX_MARGIN_TOP_MM)
    _assert_mm(section.bottom_margin, cv_export_service.DOCX_MARGIN_TOP_MM)
    _assert_mm(section.left_margin, cv_export_service.DOCX_MARGIN_SIDE_MM)
    _assert_mm(section.right_margin, cv_export_service.DOCX_MARGIN_SIDE_MM)


def test_docx_export_contains_no_forced_page_break(client, valid_payload):
    """Un saut parasite (`page_break_before`, ou un `keep_with_next` herite
    d'un style Heading) suffit a produire une seconde page."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)

    document = _export_docx(client, cv_id)

    for paragraph in document.paragraphs:
        assert paragraph.paragraph_format.page_break_before is not True
        assert paragraph.paragraph_format.keep_with_next is not True
        assert 'w:type="page"' not in paragraph._p.xml


def test_docx_density_adapts_to_the_amount_of_content():
    """Pas un gabarit uniformement plus petit pour tout le monde : un CV court
    garde ses dimensions normales, seul un CV trop long est densifie."""
    short_scale = cv_export_service._docx_scale_for(_dense_blocks(experiences=0))
    dense_scale = cv_export_service._docx_scale_for(_dense_blocks(experiences=8))

    assert short_scale == 1.0
    assert dense_scale < short_scale
    # Densifie, jamais illisible : le plancher de l'echelle reste applique.
    assert dense_scale >= cv_export_service._DOCX_SCALES[-1]


def test_docx_density_brings_a_long_cv_within_the_a4_height_budget():
    """La densite retenue doit effectivement ramener la hauteur estimee sous
    une page A4 - sinon l'echelle ne sert a rien."""
    blocks = _dense_blocks(experiences=8)
    scale = cv_export_service._docx_scale_for(blocks)

    usable_width_mm = cv_export_service.A4_WIDTH_MM - 2 * cv_export_service.DOCX_MARGIN_SIDE_MM
    budget_pt = (
        (cv_export_service.A4_HEIGHT_MM - 2 * cv_export_service.DOCX_MARGIN_TOP_MM)
        * 72
        / 25.4
        * cv_export_service.DOCX_SAFETY_RATIO
    )
    total_pt = sum(
        cv_export_service._docx_block_height_pt(kind, text, scale, usable_width_mm)
        for kind, text in blocks
    )

    assert total_pt <= budget_pt


def test_docx_export_keeps_every_section_when_content_is_densified(client, valid_payload):
    """Densifier ne doit jamais retirer de contenu (regle "ne jamais masquer
    ni couper pour simuler une page")."""
    _register_and_login(client, valid_payload)
    cv_id = _create_cv(client)
    _fill_minimal_content(client, cv_id)
    client.put(
        "/api/cv/{0}/experiences".format(cv_id),
        json=[
            {
                "job_title": "Ingénieure {0}".format(index),
                "company": "Acme {0}".format(index),
                "description": "Description détaillée de la mission. " * 6,
                "missions": ["Mission détaillée {0}".format(n) for n in range(5)],
            }
            for index in range(8)
        ],
    )

    document = _export_docx(client, cv_id)
    texts = "\n".join(paragraph.text for paragraph in document.paragraphs)

    for index in range(8):
        assert "Ingénieure {0}".format(index) in texts
    assert "Mission détaillée 4" in texts


def test_pdf_page_count_reads_the_produced_file():
    """La validation post-rendu s'appuie sur le FICHIER produit, pas sur un
    HTML qui "a l'air" de tenir : ce test fixe la mesure elle-meme."""
    writer = pypdf.PdfWriter()
    for _ in range(3):
        writer.add_blank_page(width=595, height=842)  # A4 en points
    buffer = io.BytesIO()
    writer.write(buffer)

    assert cv_export_service.pdf_page_count(buffer.getvalue()) == 3
