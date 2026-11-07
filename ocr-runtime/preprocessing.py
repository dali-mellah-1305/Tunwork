"""Pretraitement d'image avant reconnaissance PaddleOCR.

Volontairement mesure : chaque transformation est conditionnee a un signal
mesure sur l'image (piste basse resolution, faible contraste, inclinaison
reelle) plutot qu'appliquee systematiquement. Une transformation excessive
peut degrader la reconnaissance autant qu'une image brute de mauvaise
qualite.
"""

from __future__ import annotations

import io
import math
from typing import List

import cv2
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageOps

# Resolution de rasterisation des PDF. 200 DPI est un compromis courant pour
# du texte de CV (net pour l'OCR sans generer des images demesurees).
RASTER_DPI = 200
# Resolution cible du grand cote pour une image fournie directement (JPG/PNG).
# Alignee sur ce que produit deja la rasterisation PDF ci-dessus (A4 a 200 DPI
# ~= 2339 px de haut), qui donne de tres bons resultats. Mesure sur le corpus :
# une photo de CV a 980 px passe de 0.45 a 0.71 de confiance moyenne une fois
# portee a 2000 px. Au-dela (2600 px) la confiance redescend, l'interpolation
# n'ajoutant plus d'information mais amplifiant le bruit.
_MIN_DIMENSION_PX = 2000
# Plafond du grand cote (~A4 a 255 DPI) : une photo de telephone (4000 px et
# plus) est reduite avant deskew et OCR, sans perte utile pour du texte de CV.
_MAX_DIMENSION_PX = 3000
_LOW_CONTRAST_STD_THRESHOLD = 40.0
_MIN_DESKEW_ANGLE = 0.5
_MAX_DESKEW_ANGLE = 20.0


class PageTooLargeError(Exception):
    """Une page depasse le plafond de pixels/dimensions du runtime."""


class TooManyPagesError(Exception):
    """Le PDF depasse la limite de pages avant meme d'etre rasterise."""

    def __init__(self, page_count: int):
        self.page_count = page_count
        super().__init__(f"PDF de {page_count} pages, au-dela de la limite du runtime.")


def _page_zoom(width_pt: float, height_pt: float, max_pixels: int, max_dimension: int) -> float:
    """Zoom de rasterisation : 200 DPI, reduit pour respecter les plafonds.

    Leve `PageTooLargeError` si meme a 72 DPI (zoom 1.0) la page depasserait
    le plafond de pixels ou de dimension : on refuse avant toute allocation.
    """
    if not (math.isfinite(width_pt) and math.isfinite(height_pt)) or width_pt <= 0 or height_pt <= 0:
        raise PageTooLargeError("dimensions de page invalides")
    # 0.999 : PyMuPDF arrondit la taille du pixmap vers le haut, on garde une
    # marge pour que le plafond ne soit jamais depasse de quelques pixels.
    zoom = min(
        RASTER_DPI / 72.0,
        0.999 * math.sqrt(max_pixels / (width_pt * height_pt)),
        0.999 * max_dimension / max(width_pt, height_pt),
    )
    if zoom < 1.0:
        raise PageTooLargeError("page trop grande")
    return zoom


def rasterize_pdf(
    content: bytes,
    max_pages: int,
    max_pixels: int = 25_000_000,
    max_dimension: int = 8000,
) -> List[np.ndarray]:
    """Convertit chaque page d'un PDF en image RGB via PyMuPDF.

    Rejette explicitement un document trop long plutot que de le tronquer en
    silence : le nombre de pages est verifie avant toute rasterisation, pour
    ne pas depenser de calcul sur des pages qui seront de toute facon
    rejetees. La taille de chaque page est elle aussi verifiee AVANT
    `get_pixmap` (un PDF de quelques Ko peut declarer une page geante) : le
    DPI est reduit pour tenir dans `max_pixels`, sinon `PageTooLargeError`.
    """
    pages: List[np.ndarray] = []
    with fitz.open(stream=content, filetype="pdf") as document:
        if document.page_count > max_pages:
            raise TooManyPagesError(document.page_count)
        # Controle de TOUTES les pages avant de rasteriser la premiere.
        zooms = [
            _page_zoom(page.rect.width, page.rect.height, max_pixels, max_dimension) for page in document
        ]
        for page, zoom in zip(document, zooms):
            matrix = fitz.Matrix(zoom, zoom)
            pixmap = page.get_pixmap(matrix=matrix, colorspace=fitz.csRGB, alpha=False)
            array = np.frombuffer(pixmap.samples, dtype=np.uint8).reshape(pixmap.height, pixmap.width, 3)
            pages.append(array.copy())
    return pages


def decode_image(content: bytes, max_pixels: int = 25_000_000, max_dimension: int = 8000) -> np.ndarray:
    """Decode une image brute (PNG/JPEG) en tableau RGB.

    Taille controlee avant tout decodage des pixels ; l'orientation EXIF est
    appliquee (une rotation EXIF inverse largeur et hauteur : on recontrole).
    """

    def _check(size) -> None:
        width, height = size
        if width <= 0 or height <= 0 or width * height > max_pixels or max(width, height) > max_dimension:
            raise PageTooLargeError("image trop grande")

    with Image.open(io.BytesIO(content)) as image:
        _check(image.size)
        image = ImageOps.exif_transpose(image)
        _check(image.size)
        return np.array(image.convert("RGB"))


def _deskew_angle(gray: np.ndarray) -> float:
    """Estime l'angle d'inclinaison du texte via le rectangle englobant minimal."""
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    coords = cv2.findNonZero(binary)
    if coords is None or len(coords) < 50:
        return 0.0
    angle = cv2.minAreaRect(coords)[-1]
    # La convention de cv2.minAreaRect depend de la version d'OpenCV : (0, 90]
    # depuis 4.5.1 (4.10 ici), [-90, 0) avant. Dans les deux cas on ramene
    # l'angle a une rotation de faible amplitude dans [-45, 45] autour de
    # l'horizontale (un rectangle a 90 degres est un rectangle droit).
    if angle > 45:
        angle -= 90
    elif angle < -45:
        angle += 90
    return angle


def _rotate(image: np.ndarray, angle: float) -> np.ndarray:
    height, width = image.shape[:2]
    center = (width / 2, height / 2)
    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos, sin = abs(matrix[0, 0]), abs(matrix[0, 1])
    new_width = int(height * sin + width * cos)
    new_height = int(height * cos + width * sin)
    matrix[0, 2] += (new_width - width) / 2
    matrix[1, 2] += (new_height - height) / 2
    return cv2.warpAffine(
        image, matrix, (new_width, new_height), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255)
    )


def _fit_dimensions(image: np.ndarray) -> np.ndarray:
    """Agrandit une image trop petite, reduit une image trop grande (grand cote)."""
    height, width = image.shape[:2]
    longest = max(height, width)
    if longest < _MIN_DIMENSION_PX:
        scale, interpolation = _MIN_DIMENSION_PX / longest, cv2.INTER_LANCZOS4
    elif longest > _MAX_DIMENSION_PX:
        scale, interpolation = _MAX_DIMENSION_PX / longest, cv2.INTER_AREA
    else:
        return image
    new_size = (int(width * scale), int(height * scale))
    return cv2.resize(image, new_size, interpolation=interpolation)


def _enhance_contrast_if_low(image: np.ndarray, gray: np.ndarray) -> np.ndarray:
    if float(np.std(gray)) >= _LOW_CONTRAST_STD_THRESHOLD:
        return image
    lab = cv2.cvtColor(image, cv2.COLOR_RGB2LAB)
    l_channel, a_channel, b_channel = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_channel = clahe.apply(l_channel)
    lab = cv2.merge((l_channel, a_channel, b_channel))
    return cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)


def preprocess(image_rgb: np.ndarray, *, correct_orientation: bool) -> np.ndarray:
    """Applique mise a l'echelle, deskew et contraste, uniquement si necessaire."""
    image_rgb = _fit_dimensions(image_rgb)
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)

    if correct_orientation:
        angle = _deskew_angle(gray)
        if _MIN_DESKEW_ANGLE <= abs(angle) <= _MAX_DESKEW_ANGLE:
            image_rgb = _rotate(image_rgb, angle)
            gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)

    return _enhance_contrast_if_low(image_rgb, gray)
