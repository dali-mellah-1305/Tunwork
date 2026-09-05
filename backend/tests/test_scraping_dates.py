"""Tests de validation de la periode de scraping (voir plan_scraping.md section 7-8).

La validation cote backend ne doit jamais faire confiance uniquement au
frontend : ces tests portent directement sur `ScrapingStartRequest`.
"""

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from app.schemas.scraping import MAX_CUSTOM_PERIOD_DAYS, ScrapingStartRequest


def test_period_today_does_not_require_dates():
    request = ScrapingStartRequest(sources=["tunijobs"], period_mode="today")
    assert request.start_date is None
    assert request.end_date is None


def test_requires_at_least_one_source():
    with pytest.raises(ValidationError):
        ScrapingStartRequest(sources=[], period_mode="today")


def test_accepts_multiple_sources():
    request = ScrapingStartRequest(sources=["tunijobs", "keejob"], period_mode="today")
    assert request.sources == ["tunijobs", "keejob"]


def test_custom_period_requires_both_dates():
    with pytest.raises(ValidationError):
        ScrapingStartRequest(sources=["tunijobs"], period_mode="custom", start_date=date(2026, 8, 1))


def test_custom_period_rejects_start_after_end():
    with pytest.raises(ValidationError):
        ScrapingStartRequest(
            sources=["tunijobs"],
            period_mode="custom",
            start_date=date(2026, 8, 20),
            end_date=date(2026, 8, 10),
        )


def test_custom_period_accepts_start_equal_end():
    request = ScrapingStartRequest(
        sources=["tunijobs"], period_mode="custom", start_date=date(2026, 8, 20), end_date=date(2026, 8, 20)
    )
    assert request.start_date == request.end_date


def test_custom_period_rejects_future_end_date():
    future = date.today() + timedelta(days=5)
    with pytest.raises(ValidationError):
        ScrapingStartRequest(
            sources=["tunijobs"], period_mode="custom", start_date=date.today(), end_date=future
        )


def test_custom_period_rejects_range_exceeding_max_days():
    start = date.today() - timedelta(days=MAX_CUSTOM_PERIOD_DAYS + 10)
    end = date.today()
    with pytest.raises(ValidationError):
        ScrapingStartRequest(sources=["tunijobs"], period_mode="custom", start_date=start, end_date=end)
