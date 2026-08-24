"""Tests de la reconstruction d'ordre de lecture a partir de lignes OCR brutes."""

import pytest

from app.services import ocr_layout


def _line(text, bbox, confidence=0.9):
    return ocr_layout.OcrLine(text=text, confidence=confidence, bbox=bbox)


def test_empty_input_returns_no_blocks():
    assert ocr_layout.reconstruct_blocks([], page_width=1200) == []


def test_single_column_groups_paragraphs_by_vertical_gap():
    lines = [
        # Casse mixte (pas un titre) : isole ce test du comportement propre
        # aux titres de section, teste separement plus bas.
        _line("Camille Moreau", (55, 30, 400, 60)),
        _line("Développeuse", (55, 65, 250, 90)),
        # Ecart vertical important : nouvelle section.
        _line("EXPERIENCE", (55, 200, 220, 230)),
        _line("Développeuse - Acme", (55, 235, 350, 260)),
        _line("2022 - 2025", (55, 265, 250, 290)),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=900)

    assert [block.text for block in blocks] == [
        "Camille Moreau\nDéveloppeuse",
        "EXPERIENCE",
        "Développeuse - Acme\n2022 - 2025",
    ]


def test_two_columns_are_read_left_column_first_not_interleaved():
    # Sidebar gauche (x approx. 20-300) : CONTACT puis coordonnees, SKILLS.
    # Corps a droite (x approx. 500-1100) : EXPERIENCE puis son contenu.
    # Sept lignes pour depasser le seuil minimal de detection de colonnes.
    lines = [
        _line("CONTACT", (20, 40, 150, 70)),
        _line("Camille Moreau", (20, 90, 300, 120)),
        _line("camille@example.fr", (20, 130, 300, 160)),
        _line("SKILLS", (20, 300, 150, 330)),
        _line("EXPERIENCE", (500, 90, 700, 120)),
        _line("Développeuse chez Acme", (500, 180, 1100, 220)),
        _line("2022 - 2025", (500, 230, 750, 260)),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=1200)

    # La colonne de gauche est lue integralement avant la colonne de droite :
    # un tri naif par seule position verticale entrelacerait EXPERIENCE entre
    # les coordonnees et SKILLS. Les titres de section (CONTACT, SKILLS,
    # EXPERIENCE) restent isoles de leur contenu, meme peu espaces de lui.
    assert [block.text for block in blocks] == [
        "CONTACT",
        "Camille Moreau\ncamille@example.fr",
        "SKILLS",
        "EXPERIENCE",
        "Développeuse chez Acme\n2022 - 2025",
    ]


def test_few_lines_do_not_trigger_a_false_column_split():
    """Avec peu de lignes, le signal est trop faible : une seule colonne."""
    lines = [
        _line("CONTACT", (20, 40, 150, 70)),
        _line("EXPERIENCE", (500, 40, 700, 70)),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=1200)

    # Sans decoupage en colonnes, le tri retombe sur la position verticale
    # (les deux lignes sont sur la meme rangee, ordre stable par x).
    assert [block.text for block in blocks] == ["CONTACT", "EXPERIENCE"]


def test_block_confidence_is_the_mean_of_its_lines():
    lines = [
        _line("Camille Moreau", (55, 30, 400, 60), confidence=0.8),
        _line("Développeuse", (55, 65, 250, 90), confidence=1.0),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=900)

    assert len(blocks) == 1
    assert blocks[0].ocr_confidence == pytest.approx(0.9)


def test_single_uppercase_line_is_flagged_as_heading():
    lines = [
        _line("EXPERIENCE", (55, 30, 220, 60)),
        _line("Développeuse - Acme - 2022 a 2025", (55, 200, 500, 230)),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=900)

    assert blocks[0].text == "EXPERIENCE"
    assert blocks[0].is_heading is True
    assert blocks[1].is_heading is False


def test_blank_lines_are_ignored():
    lines = [
        _line("   ", (55, 30, 220, 60)),
        _line("Camille Moreau", (55, 65, 400, 90)),
    ]

    blocks = ocr_layout.reconstruct_blocks(lines, page_width=900)

    assert [block.text for block in blocks] == ["Camille Moreau"]
