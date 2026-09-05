"""Tests de la sanitization XSS de la description d'offre (voir plan_scraping.md section 15/20)."""

from app.services.scraping.sanitize import sanitize_html


def test_sanitize_strips_script_tag_and_content():
    result = sanitize_html("<p>Bonjour</p><script>alert('xss')</script>")
    assert "<script>" not in result
    assert "alert" not in result
    assert "<p>Bonjour</p>" in result


def test_sanitize_strips_event_handlers():
    result = sanitize_html('<p onclick="evil()">Cliquez</p>')
    assert "onclick" not in result
    assert "evil" not in result


def test_sanitize_strips_javascript_uri():
    result = sanitize_html('<a href="javascript:alert(1)">lien</a>')
    assert "javascript:" not in result


def test_sanitize_keeps_allowed_tags_and_safe_link():
    result = sanitize_html('<p>Texte <strong>important</strong></p><a href="https://example.com">lien</a>')
    assert "<strong>important</strong>" in result
    assert 'href="https://example.com"' in result
    assert "rel=" in result  # noopener/noreferrer ajoute automatiquement


def test_sanitize_drops_disallowed_tags_but_keeps_text():
    result = sanitize_html("<div>Bloc <iframe src='evil'></iframe>texte</div>")
    assert "<iframe" not in result
    assert "texte" in result


def test_sanitize_none_or_empty_returns_none():
    assert sanitize_html(None) is None
    assert sanitize_html("   ") is None
