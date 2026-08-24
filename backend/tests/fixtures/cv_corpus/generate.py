"""Genere un corpus OCR deterministe, sans aucune donnee personnelle reelle."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, List, Sequence, Tuple

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent
TextItem = Tuple[int, int, str]


def _pdf_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _text_pdf(path: Path, pages: Sequence[Sequence[TextItem]]) -> None:
    """Ecrit un petit PDF vectoriel ASCII dont pypdf peut extraire le texte."""

    objects: List[bytes] = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"",  # arbre des pages complete apres allocation des objets
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    page_ids: List[int] = []
    for items in pages:
        page_id = len(objects) + 1
        content_id = page_id + 1
        page_ids.append(page_id)
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>"
            ).encode("ascii")
        )
        commands = [
            f"BT /F1 11 Tf {x} {y} Td ({_pdf_escape(text)}) Tj ET" for x, y, text in items
        ]
        stream = "\n".join(commands).encode("ascii")
        objects.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")

    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[1] = f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>".encode("ascii")

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n"
        ).encode("ascii")
    )
    path.write_bytes(output)


def _page(lines: Iterable[Tuple[int, int, str]], size=(900, 1200)) -> Image.Image:
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    for x, y, text in lines:
        draw.multiline_text((x, y), text, fill="black", spacing=8)
    return image


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    _text_pdf(
        ROOT / "fr_une_colonne_texte.pdf",
        [[
            (55, 790, "CAMILLE EXEMPLE - DEVELOPPEUSE LOGICIEL"),
            (55, 750, "camille@example.test | Paris, France"),
            (55, 690, "EXPERIENCE"),
            (55, 660, "Developpeuse - Societe Exemple - 2022-05 a 2025-03"),
            (55, 620, "Python, FastAPI, PostgreSQL"),
            (55, 560, "FORMATION"),
            (55, 530, "Master Informatique - Universite Exemple - 2022"),
        ]],
    )
    _text_pdf(
        ROOT / "en_deux_colonnes_texte.pdf",
        [[
            (45, 790, "ALEX EXAMPLE"),
            (45, 745, "CONTACT"),
            (45, 720, "alex@example.test"),
            (45, 695, "London, UK"),
            (45, 640, "SKILLS"),
            (45, 615, "Python | Docker | SQL"),
            (285, 745, "EXPERIENCE"),
            (285, 715, "Data Engineer - Example Ltd"),
            (285, 690, "2021-09 - Present"),
            (285, 640, "EDUCATION"),
            (285, 615, "BSc Computer Science - Example College"),
        ]],
    )

    low_res = _page(
        [
            (35, 35, "CV SYNTHETIQUE FR"),
            (35, 100, "CONTACT\nlea@example.test\nLyon, France"),
            (35, 260, "EXPERIENCE\nAnalyste - Entreprise Exemple\n2020-01 - 2023-06"),
            (35, 460, "COMPETENCES\nExcel\nSQL\nCommunication"),
        ],
        size=(600, 800),
    ).resize((300, 400))
    low_res.save(ROOT / "fr_scan_basse_resolution.png")
    low_res.save(ROOT / "fr_scan_basse_resolution.pdf", "PDF", resolution=72.0)

    page_one = _page(
        [
            (45, 35, "ENGLISH SYNTHETIC CV - PAGE 1"),
            (45, 110, "PROFILE\nCloud engineer focused on reliable systems."),
            (45, 260, "EXPERIENCE\nCloud Engineer - Example Cloud\n2023-02 - Present"),
        ]
    )
    page_two = _page(
        [
            (45, 35, "ENGLISH SYNTHETIC CV - PAGE 2"),
            (45, 110, "PROJECTS\nMonitoring Lab - Prometheus, Grafana"),
            (45, 260, "LANGUAGES\nEnglish\nFrench - B2"),
        ]
    )
    page_one.save(
        ROOT / "en_scan_multipage.pdf",
        "PDF",
        save_all=True,
        append_images=[page_two],
        resolution=110.0,
    )

    photo = _page(
        [
            (55, 45, "PHOTO CV SYNTHETIQUE"),
            (55, 120, "MORGAN EXAMPLE\nmorgan@example.test"),
            (55, 270, "EXPERIENCE\nProduct Designer - Example Studio"),
            (55, 430, "SKILLS\nFigma\nResearch\nPrototyping"),
        ],
        size=(700, 900),
    )
    photo.rotate(7, expand=True, fillcolor="white").save(
        ROOT / "fr_photo_inclinee.jpg", quality=82, optimize=True
    )

    manifest = {
        "generated": True,
        "contains_personal_data": False,
        "fixtures": {
            "fr_une_colonne_texte.pdf": ["CAMILLE EXEMPLE", "Python", "2022-05"],
            "en_deux_colonnes_texte.pdf": ["ALEX EXAMPLE", "EXPERIENCE", "SKILLS"],
            "fr_scan_basse_resolution.pdf": ["CV SYNTHETIQUE FR", "Analyste", "SQL"],
            "en_scan_multipage.pdf": ["PAGE 1", "PAGE 2", "Monitoring Lab"],
            "fr_photo_inclinee.jpg": ["PHOTO CV SYNTHETIQUE", "Product Designer", "Figma"],
        },
    }
    (ROOT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
