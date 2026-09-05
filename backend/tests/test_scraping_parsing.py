"""Tests de parsing des sources de scraping, sur fixtures (jamais le site reel)."""

import pytest

from app.services.scraping.errors import ParsingError, UnexpectedStructureError
from app.services.scraping.sources.keejob import KeejobSource
from app.services.scraping.sources.tunijobs import TuniJobsSource
from app.services.scraping.sources.tunisietravail import TunisieTravailSource
from tests.scraping_helpers import FakeFetcher, read_fixture


def test_tunijobs_parse_listing_extracts_offers():
    html = read_fixture("tunijobs_listing.html")
    offers = TuniJobsSource().parse_listing(html)

    assert len(offers) == 2
    first = offers[0]
    assert first.title == "Support Commercial – Prise de commandes"
    assert first.company_name == "BackOff Solutions"
    assert first.contract_type == "CDI"
    assert first.experience_level == "1-2 ans"
    assert "CRM" in first.skills
    assert "+2 de plus" not in first.skills  # le chip "+N de plus" n'est pas une competence
    assert first.publication_date_raw == "il y a 9 jours"
    assert first.source_url.startswith("https://www.tunijobs.com/company/")


def test_tunijobs_needs_detail_always_true():
    offers = TuniJobsSource().parse_listing(read_fixture("tunijobs_listing.html"))
    assert TuniJobsSource().needs_detail(offers[0]) is True


def test_tunijobs_parse_detail_merges_json_ld_and_dom():
    offers = TuniJobsSource().parse_listing(read_fixture("tunijobs_listing.html"))
    raw = offers[1]  # offre "gtsimmo", correspond a la fixture detail
    detail_html = read_fixture("tunijobs_detail.html")

    merged = TuniJobsSource().parse_detail(detail_html, raw)

    assert merged.title == "Recrutement Conseiller Immobilier Commercial (H/F)"
    assert merged.company_name == "gtsimmo"
    assert merged.location == "Montplaisir, Tunis"
    assert merged.contract_type == "CDD"
    assert merged.experience_level == "2-5 ans"
    assert merged.education_level is None  # "—" doit etre normalise en None
    assert "Négociation B2B" in merged.skills  # deja present via le listing, pas duplique
    assert merged.publication_date_raw == "2026-08-20T12:54:11.891Z"
    assert merged.expiration_date_raw == "2026-09-19T12:54:11.891Z"
    # parse_detail ne sanitize pas : c'est le role de normalize_offer en aval
    # (voir test_scraping_normalizer.py et test_scraping_sanitize.py).
    assert "A propos" in (merged.description_html or "")


def test_tunisietravail_listing_raises_on_unexpected_structure():
    """Une premiere page sans aucune offre extractible est un changement de structure, pas un succes vide."""
    source = TunisieTravailSource()
    fetcher = FakeFetcher({
        f"{source.base_url}/": (200, read_fixture("broken_listing.html")),
    })

    with pytest.raises(UnexpectedStructureError):
        list(source.iter_listing_pages(fetcher, max_pages=5))


# --------------------------------------------------------------------------
# TunisieTravail (fixtures capturees le 2026-09-01, voir Tjob.md section 9)
# --------------------------------------------------------------------------


def test_tunisietravail_parse_listing_extracts_offers():
    html = read_fixture("tunisietravail_listing.html")
    offers = TunisieTravailSource().parse_listing(html)

    assert len(offers) == 14
    first = offers[0]
    assert first.title == "Coenergy recrute Assistante Commerciale"
    assert first.source_url == "https://www.tunisietravail.net/coenergy-recrute-assistante-commerciale-132973/"
    assert first.source == "tunisietravail"
    # Le listing ne donne qu'un titre/URL : le reste vient de la page detail.
    assert first.company_name is None
    assert first.publication_date_raw is None


def test_tunisietravail_needs_detail_always_true():
    offers = TunisieTravailSource().parse_listing(read_fixture("tunisietravail_listing.html"))
    assert TunisieTravailSource().needs_detail(offers[0]) is True


def test_tunisietravail_parse_detail_reads_json_ld():
    offers = TunisieTravailSource().parse_listing(read_fixture("tunisietravail_listing.html"))
    raw = offers[1]  # correspond a la fixture detail (community-manager-102898)
    detail_html = read_fixture("tunisietravail_detail.html")

    merged = TunisieTravailSource().parse_detail(detail_html, raw)

    assert merged.title == "Community Manager"
    assert merged.company_name == "Coenergy"
    assert merged.location == "Tunis"
    assert merged.publication_date_raw == "2026-09-01"
    assert merged.expiration_date_raw == "2027-03-01T23:59:59+01:00"
    assert merged.external_id == "102898"
    assert merged.description_text  # extrait texte brut du JSON-LD, jamais vide sur cette fixture
    assert merged.description_html is None  # pas de HTML sur cette source (voir docstring du module)


def test_tunisietravail_parse_detail_raises_when_json_ld_missing():
    offers = TunisieTravailSource().parse_listing(read_fixture("tunisietravail_listing.html"))
    with pytest.raises(ParsingError):
        TunisieTravailSource().parse_detail("<html><body>Page sans JSON-LD</body></html>", offers[0])


# --------------------------------------------------------------------------
# Keejob (fixtures capturees le 2026-09-01, voir Tjob.md section 10)
# --------------------------------------------------------------------------


def test_keejob_parse_listing_extracts_offers():
    html = read_fixture("keejob_listing.html")
    offers = KeejobSource().parse_listing(html)

    assert len(offers) == 15
    second = offers[1]
    assert second.title == "DEBT COLLECTOR AGENT"
    assert second.source == "keejob"
    assert second.company_name == "ETAI TUNISIE/INFOPRO DIGITAL"
    assert second.contract_type == "CDI"
    assert "publicité" in (second.category or "")
    assert "Ariana" in (second.location or "")
    assert second.publication_date_raw == "1 septembre 2026"
    assert second.external_id == "245056"
    assert second.source_url == "https://www.keejob.com/offres-emploi/245056/debt-collector-agent/"


def test_keejob_needs_detail_always_true():
    offers = KeejobSource().parse_listing(read_fixture("keejob_listing.html"))
    assert KeejobSource().needs_detail(offers[0]) is True


def test_keejob_parse_detail_merges_labelled_fields_and_description():
    offers = KeejobSource().parse_listing(read_fixture("keejob_listing.html"))
    raw = offers[1]  # correspond a la fixture detail (245056, debt-collector-agent)
    detail_html = read_fixture("keejob_detail.html")

    merged = KeejobSource().parse_detail(detail_html, raw)

    assert merged.title == "DEBT COLLECTOR AGENT"
    assert merged.experience_level == "Entre 1 et 2 ans"
    assert merged.education_level == "Formations professionnelles"
    assert merged.source_reference == "245056"
    # Deja fourni par le listing : parse_detail ne doit pas l'ecraser par une valeur differente.
    assert merged.contract_type == "CDI"
    assert "prose" in (merged.description_html or "")


def test_keejob_parse_detail_raises_when_description_missing():
    offers = KeejobSource().parse_listing(read_fixture("keejob_listing.html"))
    with pytest.raises(ParsingError):
        KeejobSource().parse_detail("<html><body><h1>Titre</h1></body></html>", offers[0])
