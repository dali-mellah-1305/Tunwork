"""Tests de preprocessing.py (sans modele Paddle).

Lancer avec le venv du runtime (pytest n'y est pas installe) :
    ocr-runtime\\.venv\\Scripts\\python.exe -m unittest discover -s ocr-runtime/tests -v
"""

import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import fitz  # noqa: E402
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import preprocessing  # noqa: E402


def _pdf(sizes):
    document = fitz.open()
    for width, height in sizes:
        document.new_page(width=width, height=height)
    data = document.tobytes()
    document.close()
    return data


def _png(width, height):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buffer, format="PNG")
    return buffer.getvalue()


class RasterizePdfGuards(unittest.TestCase):
    def test_giant_page_is_rejected_before_any_pixmap_allocation(self):
        content = _pdf([(14400, 14400)])
        with mock.patch.object(fitz.Page, "get_pixmap") as get_pixmap:
            with self.assertRaises(preprocessing.PageTooLargeError):
                preprocessing.rasterize_pdf(content, max_pages=5)
        get_pixmap.assert_not_called()

    def test_a_giant_later_page_prevents_rasterizing_earlier_pages(self):
        content = _pdf([(595, 842), (14400, 14400)])
        with mock.patch.object(fitz.Page, "get_pixmap") as get_pixmap:
            with self.assertRaises(preprocessing.PageTooLargeError):
                preprocessing.rasterize_pdf(content, max_pages=5)
        get_pixmap.assert_not_called()

    def test_a4_is_rendered_at_200_dpi(self):
        pages = preprocessing.rasterize_pdf(_pdf([(595, 842)]), max_pages=5)
        self.assertEqual(len(pages), 1)
        height, width = pages[0].shape[:2]
        self.assertAlmostEqual(width, 595 * 200 / 72, delta=2)
        self.assertAlmostEqual(height, 842 * 200 / 72, delta=2)

    def test_a3_page_is_accepted_with_a_lower_dpi_within_the_pixel_cap(self):
        # A0 (2384 x 3370 pt) a 200 DPI depasserait 25 MP : le DPI est reduit.
        pages = preprocessing.rasterize_pdf(_pdf([(2384, 3370)]), max_pages=5)
        height, width = pages[0].shape[:2]
        self.assertLessEqual(width * height, 25_000_000)
        self.assertLessEqual(max(width, height), 8000)
        self.assertGreater(width, 2384)  # au moins 72 DPI

    def test_too_many_pages_is_still_rejected(self):
        with self.assertRaises(preprocessing.TooManyPagesError):
            preprocessing.rasterize_pdf(_pdf([(595, 842)] * 3), max_pages=2)


class DecodeImageGuards(unittest.TestCase):
    def test_oversized_dimension_is_rejected(self):
        with self.assertRaises(preprocessing.PageTooLargeError):
            preprocessing.decode_image(_png(9000, 10))

    def test_oversized_pixel_count_is_rejected(self):
        with self.assertRaises(preprocessing.PageTooLargeError):
            preprocessing.decode_image(_png(6000, 5000))  # 30 MP, cotes < 8000

    def test_regular_image_is_decoded_as_rgb(self):
        array = preprocessing.decode_image(_png(120, 80))
        self.assertEqual(array.shape, (80, 120, 3))

    def test_exif_orientation_is_applied(self):
        image = Image.new("RGB", (120, 80), "white")
        exif = Image.Exif()
        exif[0x0112] = 6  # rotation de 90 degres a l'affichage
        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", exif=exif)
        array = preprocessing.decode_image(buffer.getvalue())
        self.assertEqual(array.shape[:2], (120, 80))


def _text_page(width=1500, height=2100):
    """Page blanche avec de nombreuses lignes de texte noir (deterministe)."""
    image = np.full((height, width, 3), 255, dtype=np.uint8)
    for row in range(30):
        y = 90 + row * 66
        cv2.putText(
            image, "Developpeur logiciel Python PostgreSQL Docker " + str(row),
            (80, y), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 2, cv2.LINE_AA,
        )
    return image


def _measured_skew(image_rgb):
    """Inclinaison residuelle, mesuree INDEPENDAMMENT de _deskew_angle.

    Cherche l'angle de rotation qui maximise la variance du profil de
    projection horizontale (les lignes de texte deviennent bien separees).
    Convention : angle > 0 = inclinaison anti-horaire de `_rotate`.
    """
    gray = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2GRAY)
    small = cv2.resize(gray, None, fx=0.4, fy=0.4, interpolation=cv2.INTER_AREA)
    binary = (small < 128).astype(np.float32)
    height, width = binary.shape
    best_angle, best_score = 0.0, -1.0
    for angle in np.arange(-30.0, 30.01, 0.25):
        matrix = cv2.getRotationMatrix2D((width / 2, height / 2), float(angle), 1.0)
        rotated = cv2.warpAffine(binary, matrix, (width, height), flags=cv2.INTER_LINEAR)
        score = float(np.var(rotated.sum(axis=1)))
        if score > best_score:
            best_angle, best_score = float(angle), score
    # `best_angle` est la rotation qui REDRESSE ; l'inclinaison subie est son oppose.
    return -best_angle


class DeskewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = _text_page()

    def _skewed(self, angle):
        return preprocessing._rotate(self.page, angle)

    def test_measurement_helper_sees_the_skew_it_is_given(self):
        for angle in (-10.0, -3.0, 0.0, 3.0, 10.0):
            with self.subTest(angle=angle):
                self.assertAlmostEqual(_measured_skew(self._skewed(angle)), angle, delta=1.0)

    def test_small_and_medium_skews_are_corrected_in_both_directions(self):
        for angle in (-10.0, -3.0, 3.0, 10.0):
            with self.subTest(angle=angle):
                corrected = preprocessing.preprocess(self._skewed(angle), correct_orientation=True)
                self.assertLess(abs(_measured_skew(corrected)), 1.0)

    def test_straight_page_is_left_untouched(self):
        result = preprocessing.preprocess(self.page, correct_orientation=True)
        self.assertEqual(result.shape, self.page.shape)
        self.assertTrue(np.array_equal(result, self.page))

    def test_skew_beyond_the_window_is_not_rotated(self):
        skewed = self._skewed(25.0)
        result = preprocessing.preprocess(skewed, correct_orientation=True)
        self.assertEqual(result.shape, skewed.shape)

    def test_no_correction_when_orientation_correction_is_disabled(self):
        skewed = self._skewed(5.0)
        result = preprocessing.preprocess(skewed, correct_orientation=False)
        self.assertTrue(np.array_equal(result, skewed))


if __name__ == "__main__":
    unittest.main()
