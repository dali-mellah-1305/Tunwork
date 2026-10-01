from datetime import datetime, timedelta, timezone
import pytest
from fastapi import HTTPException
from app.services import email_verification as emails


@pytest.fixture
def code(monkeypatch):
    monkeypatch.setattr(emails.secrets, "randbelow", lambda _: 123456)
    monkeypatch.setattr(emails, "send_code", lambda *args: None)
    return "123456"


def test_code_bound_to_email_purpose_browser_and_single_use(db_session, code):
    emails.issue(db_session, "person@example.com", "reset", "browser")
    assert "123456" not in str(list(db_session.email_challenges.find()))
    for email, purpose, browser in [("other@example.com", "reset", "browser"),
                                     ("person@example.com", "oauth", "browser"),
                                     ("person@example.com", "reset", "other")]:
        with pytest.raises(HTTPException):
            emails.consume(db_session, email, purpose, browser, code)
    emails.consume(db_session, "person@example.com", "reset", "browser", code)
    with pytest.raises(HTTPException):
        emails.consume(db_session, "person@example.com", "reset", "browser", code)


def test_five_attempts_and_send_rate(db_session, code):
    emails.issue(db_session, "person@example.com", "reset", "browser")
    with pytest.raises(HTTPException) as exc:
        emails.issue(db_session, "person@example.com", "reset", "another-browser")
    assert exc.value.status_code == 429
    for _ in range(5):
        with pytest.raises(HTTPException):
            emails.consume(db_session, "person@example.com", "reset", "browser", "654321")
    with pytest.raises(HTTPException):
        emails.consume(db_session, "person@example.com", "reset", "browser", code)


def test_expiry_enforced_even_before_ttl_cleanup(db_session, code):
    emails.issue(db_session, "person@example.com", "reset", "browser")
    db_session.email_challenges.update_many({}, {"$set": {"expires_at": datetime.now(timezone.utc) - timedelta(seconds=1)}})
    with pytest.raises(HTTPException):
        emails.consume(db_session, "person@example.com", "reset", "browser", code)
