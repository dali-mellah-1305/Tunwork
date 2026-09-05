"""Tests de l'extraction JSON-LD partagee par les sources (voir jsonld.py)."""

from app.services.scraping.jsonld import extract_all_job_postings, extract_job_posting


def _html_with_scripts(*scripts: str) -> str:
    blocks = "\n".join(f'<script type="application/ld+json">{s}</script>' for s in scripts)
    return f"<html><head>{blocks}</head><body></body></html>"


def test_extract_job_posting_finds_it_among_other_schema_types():
    """Reproduit la structure reelle de TunisieTravail : WebSite + Organization + JobPosting
    dans des balises <script> distinctes (Tjob.md section 9)."""
    html = _html_with_scripts(
        '{"@context":"https://schema.org","@type":"WebSite","url":"https://example.test/"}',
        '{"@context":"https://schema.org","@type":"Organization","url":"https://example.test/"}',
        '{"@context":"https://schema.org","@type":"JobPosting","title":"Comptable"}',
    )

    posting = extract_job_posting(html)

    assert posting is not None
    assert posting["title"] == "Comptable"


def test_extract_job_posting_repairs_invalid_apostrophe_escape():
    """Bug reel constate en production le 2026-09-01 (Tjob.md section 21) : le
    generateur JSON-LD de TunisieTravail echappe les apostrophes en `\\'`,
    une sequence invalide en JSON strict (`json.loads` leve JSONDecodeError
    sans le repli de `_repair_invalid_escapes`)."""
    html = _html_with_scripts(
        r'{"@context":"https://schema.org","@type":"JobPosting",'
        r'"title":"Des Collaborateurs",'
        r'"description":"N\'hesitez pas a nous contacter."}'
    )

    posting = extract_job_posting(html)

    assert posting is not None
    assert posting["title"] == "Des Collaborateurs"
    assert posting["description"] == "N'hesitez pas a nous contacter."


def test_extract_job_posting_returns_none_when_unparseable_even_after_repair():
    html = _html_with_scripts("{ceci n'est pas du JSON valide")

    assert extract_job_posting(html) is None
    assert extract_all_job_postings(html) == []


def test_extract_job_posting_handles_graph_wrapped_document():
    html = _html_with_scripts(
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"Organization","url":"https://example.test/"},'
        '{"@type":"JobPosting","title":"Developpeur"}'
        "]}"
    )

    posting = extract_job_posting(html)

    assert posting is not None
    assert posting["title"] == "Developpeur"


def test_extract_job_posting_returns_none_without_any_ld_json():
    assert extract_job_posting("<html><body>Rien ici</body></html>") is None
