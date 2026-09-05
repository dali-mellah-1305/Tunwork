"""Tests de la couche de normalisation (voir plan_scraping.md section 15)."""

from datetime import date

from app.services.scraping.base import RawOffer
from app.services.scraping.normalizer import (
    normalize_offer,
    normalize_url,
    normalize_whitespace,
    parse_flexible_date,
)


def test_normalize_whitespace_collapses_and_unescapes():
    assert normalize_whitespace("  Titre   avec\n\tespaces  ") == "Titre avec espaces"
    assert normalize_whitespace("Ressources&nbsp;Humaines") == "Ressources Humaines"
    assert normalize_whitespace("Comp&eacute;tences") == "Compétences"
    assert normalize_whitespace("   ") is None
    assert normalize_whitespace(None) is None


def test_normalize_url_strips_tracking_params_and_trailing_slash():
    dirty = "HTTP://Example.com/jobs/offre-1/?utm_source=fb&ref_src=abc&page=2"
    assert normalize_url(dirty) == "https://example.com/jobs/offre-1?page=2"


def test_normalize_url_drops_trailing_slash_on_bare_path():
    assert normalize_url("https://example.com/jobs/") == "https://example.com/jobs"


def test_parse_flexible_date_iso_variants():
    assert parse_flexible_date("2026-08-20T12:54:11.891Z") == date(2026, 8, 20)
    assert parse_flexible_date("2025-06-10") == date(2025, 6, 10)


def test_parse_flexible_date_french_text():
    assert parse_flexible_date("20 juin 2026") == date(2026, 6, 20)


def test_parse_flexible_date_relative_expressions():
    reference = date(2026, 8, 29)
    assert parse_flexible_date("Aujourd'hui", reference=reference) == reference
    assert parse_flexible_date("Hier", reference=reference) == date(2026, 8, 28)
    assert parse_flexible_date("il y a 9 jours", reference=reference) == date(2026, 8, 20)
    assert parse_flexible_date("il y a un an", reference=reference) == date(2025, 8, 29)


def test_parse_flexible_date_unparseable_returns_none():
    assert parse_flexible_date("format inconnu") is None
    assert parse_flexible_date(None) is None


def test_normalize_offer_produces_expected_shape():
    raw = RawOffer(
        title="  Développeur   Python  ",
        source_url="https://example.com/jobs/1?utm_source=x",
        source="tunijobs",
        company_name="  ACME  ",
        description_html="<p>Texte</p><script>alert(1)</script>",
        skills=["Python", "python", "  Django  "],
        publication_date_raw="2026-08-20",
    )

    normalized = normalize_offer(raw)

    assert normalized["title"] == "Développeur Python"
    assert normalized["company_name"] == "ACME"
    assert normalized["description_html"] == "<p>Texte</p>"
    assert normalized["description_text"] == "Texte"
    assert normalized["skills"] == ["Python", "Django"]  # deduplique insensible a la casse
    assert normalized["publication_date"] == date(2026, 8, 20)
    assert normalized["source_url"] == "https://example.com/jobs/1"
