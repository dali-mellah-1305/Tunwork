"""Reconstruction de l'ordre de lecture a partir de lignes positionnees.

Utilise pour les deux sources de lignes sans mise en page : le moteur OCR par
defaut (PP-OCRv5, contrat `lines` de `ocr_service._normalise_response`) et la
couche texte des PDF natifs (`cv_import_service._native_page`). Le moteur
optionnel VL-1.5 renvoie deja des blocs ordonnes et n'y passe pas.

PaddleOCR (pipeline PP-OCRv5 : detection + reconnaissance) ne fait
aucune analyse de mise en page : il renvoie un sac de lignes positionnees,
sans regroupement en paragraphes ni ordre de lecture au-dela de l'ordre de
detection. Ce module recree cette structure a partir des
seules coordonnees, pour qu'un CV a colonnes (sidebar CONTACT/SKILLS a cote du
corps EXPERIENCE/FORMATION) ne soit pas aplati en un tri naif par position
verticale, ce qui entrelacerait les deux colonnes ligne par ligne.

Algorithme, volontairement simple et deterministe (pas de modele) :
1. Detection de colonnes par un profil de projection horizontale : recherche
   de bandes verticales quasi vides sur une grande partie de la hauteur du
   texte (un vrai fosse de colonnes), pas un simple trou local entre deux
   mots.
2. A l'interieur de chaque colonne, tri haut -> bas puis regroupement des
   lignes proches en blocs/paragraphes selon l'ecart vertical entre lignes.
3. Concatenation des colonnes de gauche a droite (chaque colonne lue en
   entier avant la suivante), ce qui correspond a la convention de lecture
   d'une sidebar de CV comme d'une mise en page journal.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

Bbox = Tuple[float, float, float, float]  # x0, y0, x1, y1


@dataclass(frozen=True)
class OcrLine:
    """Une detection ligne par ligne telle que renvoyee par PaddleOCR."""

    text: str
    confidence: Optional[float]
    bbox: Bbox


@dataclass(frozen=True)
class LayoutBlock:
    """Un bloc reconstruit (paragraphe ou titre) pret a devenir un `OcrBlock`."""

    text: str
    bbox: Bbox
    ocr_confidence: Optional[float]
    is_heading: bool


# Un fosse de colonnes doit etre au moins aussi large que ceci (le plus grand
# des deux seuils) pour etre retenu - evite de scinder sur un simple espacement
# entre deux mots ou une indentation de puce.
_MIN_GAP_RATIO_OF_WIDTH = 0.03
_MIN_GAP_PX = 24.0
# Un bucket du profil horizontal est considere "vide" si les lignes qui le
# recouvrent representent moins de cette fraction de la masse verticale totale
# du texte - une vraie colonne laisse un fosse quasi constamment vide sur la
# hauteur, contrairement a un trou local entre deux mots isoles.
_GAP_MAX_COVERAGE = 0.05
_PROJECTION_BUCKETS = 160
# Sous ce nombre de lignes, le signal est trop faible pour detecter des
# colonnes de facon fiable : mieux vaut une seule colonne qu'un faux decoupage.
_MIN_LINES_FOR_COLUMN_SPLIT = 6
_MAX_COLUMNS = 3
# Nouveau bloc/paragraphe si l'ecart vertical entre deux lignes depasse ce
# multiple de la hauteur de ligne mediane de la colonne.
_PARAGRAPH_GAP_FACTOR = 1.6
_HEADING_MAX_CHARS = 40


def _line_height(line: OcrLine) -> float:
    return max(1.0, line.bbox[3] - line.bbox[1])


def _find_column_ranges(lines: Sequence[OcrLine], x_min: float, x_max: float) -> List[Tuple[float, float]]:
    """Detecte les bandes verticales quasi vides et renvoie les colonnes resultantes.

    Renvoie toujours au moins une colonne (la page entiere) si aucun fosse
    exploitable n'est trouve.
    """
    width = x_max - x_min
    if width <= 0 or len(lines) < _MIN_LINES_FOR_COLUMN_SPLIT:
        return [(x_min, x_max)]

    bucket_width = width / _PROJECTION_BUCKETS
    coverage = [0.0] * _PROJECTION_BUCKETS
    total_mass = 0.0
    for line in lines:
        x0, _, x1, _ = line.bbox
        mass = _line_height(line)
        total_mass += mass
        first = max(0, min(_PROJECTION_BUCKETS - 1, int((x0 - x_min) / bucket_width)))
        last = max(0, min(_PROJECTION_BUCKETS - 1, int((x1 - x_min) / bucket_width)))
        for bucket in range(first, last + 1):
            coverage[bucket] += mass
    if total_mass <= 0:
        return [(x_min, x_max)]

    is_gap = [value / total_mass < _GAP_MAX_COVERAGE for value in coverage]
    # La marge avant la premiere ligne et apres la derniere n'est pas un fosse
    # de colonnes (rien ne la borde des deux cotes) : seuls les buckets entre
    # la premiere et la derniere zone couverte sont des candidats.
    covered_buckets = [index for index, gap in enumerate(is_gap) if not gap]
    if not covered_buckets:
        return [(x_min, x_max)]
    first_covered, last_covered = covered_buckets[0], covered_buckets[-1]

    min_gap_width = max(_MIN_GAP_PX, _MIN_GAP_RATIO_OF_WIDTH * width)
    min_gap_buckets = max(1, int(min_gap_width / bucket_width))

    # Fusionne les runs de buckets vides consecutifs assez larges en bornes de
    # colonnes (position ou une colonne se termine et la suivante commence).
    boundaries: List[float] = []
    run_start: Optional[int] = None
    for index in range(first_covered, last_covered + 1):
        if is_gap[index] and run_start is None:
            run_start = index
        elif not is_gap[index] and run_start is not None:
            if index - run_start >= min_gap_buckets:
                mid_bucket = (run_start + index) / 2
                boundaries.append(x_min + mid_bucket * bucket_width)
            run_start = None

    if not boundaries:
        return [(x_min, x_max)]

    boundaries = boundaries[: _MAX_COLUMNS - 1]
    edges = [x_min, *boundaries, x_max]
    return [(edges[i], edges[i + 1]) for i in range(len(edges) - 1)]


def _assign_to_column(line: OcrLine, columns: Sequence[Tuple[float, float]]) -> int:
    center = (line.bbox[0] + line.bbox[2]) / 2
    for index, (start, end) in enumerate(columns):
        if start <= center < end:
            return index
    return len(columns) - 1


def _vertical_overlap_ratio(a: OcrLine, b: OcrLine) -> float:
    top = max(a.bbox[1], b.bbox[1])
    bottom = min(a.bbox[3], b.bbox[3])
    overlap = max(0.0, bottom - top)
    shorter = min(_line_height(a), _line_height(b))
    return overlap / shorter if shorter > 0 else 0.0


def _horizontally_disjoint(a: OcrLine, b: OcrLine) -> bool:
    return a.bbox[2] <= b.bbox[0] or b.bbox[2] <= a.bbox[0]


def _looks_like_heading(text: str) -> bool:
    """Titre de section probable (ex. EXPERIENCE, COMPETENCES, SKILLS)."""
    stripped = text.strip()
    return (
        bool(stripped)
        and len(stripped) <= _HEADING_MAX_CHARS
        and any(char.isalpha() for char in stripped)
        and stripped == stripped.upper()
    )


def _group_into_blocks(lines: Sequence[OcrLine]) -> List[LayoutBlock]:
    """Regroupe des lignes deja triees (haut -> bas) d'une meme colonne en blocs."""
    if not lines:
        return []

    heights = sorted(_line_height(line) for line in lines)
    median_height = heights[len(heights) // 2]
    gap_threshold = median_height * _PARAGRAPH_GAP_FACTOR

    groups: List[List[OcrLine]] = [[lines[0]]]
    for previous, current in zip(lines, lines[1:]):
        vertical_gap = current.bbox[1] - previous.bbox[3]
        # Deux lignes sur la meme rangee mais sans recouvrement horizontal
        # (ex. un intitule a gauche et une date a droite d'une meme ligne
        # visuelle) sont probablement deux champs distincts, pas la suite d'un
        # meme paragraphe, meme quand l'ecart vertical brut est faible ou
        # negatif.
        same_row_different_field = (
            _vertical_overlap_ratio(previous, current) > 0.3 and _horizontally_disjoint(previous, current)
        )
        # Un titre de section (EXPERIENCE, SKILLS...) reste toujours isole,
        # meme colle a la ligne suivante : sinon il fusionnerait dans le meme
        # bloc que son contenu et perdrait sa detection `is_heading`.
        heading_boundary = _looks_like_heading(current.text) or _looks_like_heading(previous.text)
        if vertical_gap > gap_threshold or same_row_different_field or heading_boundary:
            groups.append([current])
        else:
            groups[-1].append(current)

    blocks: List[LayoutBlock] = []
    for group in groups:
        text = "\n".join(line.text for line in group if line.text.strip())
        if not text:
            continue
        x0 = min(line.bbox[0] for line in group)
        y0 = min(line.bbox[1] for line in group)
        x1 = max(line.bbox[2] for line in group)
        y1 = max(line.bbox[3] for line in group)
        confidences = [line.confidence for line in group if line.confidence is not None]
        ocr_confidence = sum(confidences) / len(confidences) if confidences else None
        is_heading = len(group) == 1 and _looks_like_heading(text)
        blocks.append(
            LayoutBlock(
                text=text,
                bbox=(x0, y0, x1, y1),
                ocr_confidence=ocr_confidence,
                is_heading=is_heading,
            )
        )
    return blocks


def reconstruct_blocks(lines: Sequence[OcrLine], page_width: float) -> List[LayoutBlock]:
    """Reconstruit l'ordre de lecture d'une page a partir de ses lignes OCR brutes."""
    usable_lines = [line for line in lines if line.text.strip()]
    if not usable_lines:
        return []

    content_x_max = max(line.bbox[2] for line in usable_lines)
    x_min = min(line.bbox[0] for line in usable_lines)
    x_max = max(page_width, content_x_max) if page_width > 0 else content_x_max
    columns = _find_column_ranges(usable_lines, x_min, x_max)

    lines_by_column: List[List[OcrLine]] = [[] for _ in columns]
    for line in usable_lines:
        lines_by_column[_assign_to_column(line, columns)].append(line)

    blocks: List[LayoutBlock] = []
    for column_lines in lines_by_column:
        column_lines.sort(key=lambda line: (line.bbox[1], line.bbox[0]))
        blocks.extend(_group_into_blocks(column_lines))
    return blocks
