from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.login_session import LoginSession
from celestia.shared.domain.enums.login_state import LoginState

NOW = datetime(2026, 11, 9, 9, 0, tzinfo=UTC)
URL = "https://claude.com/cai/oauth/authorize?state=example"


def test_should_round_trip_the_pending_login_when_the_document_is_read():
    # Arrange
    target = LoginSession.from_document

    # Act
    session = target(
        {
            "url": URL,
            "started_at": "2026-11-09T09:00:00Z",
            "deadline": "2026-11-09T09:10:00Z",
            "state": "pending",
        }
    )

    # Assert
    assert session == LoginSession(URL, NOW, NOW + timedelta(minutes=10))


@pytest.mark.parametrize(
    "document",
    [
        None,
        [],
        {"url": "", "started_at": "2026-11-09T09:00:00Z", "deadline": "2026-11-09T09:10:00Z"},
        {"url": URL, "started_at": "yesterday", "deadline": "2026-11-09T09:10:00Z"},
        {"url": URL, "started_at": "2026-11-09T09:00:00Z", "state": "pending"},
        {"url": URL, "started_at": "2026-11-09T09:00:00Z", "deadline": "2026-11-09T09:10:00Z", "state": "?"},
    ],
    ids=["none", "list", "no-url", "bad-start", "no-deadline", "bad-state"],
)
def test_should_read_no_login_when_the_document_is_not_a_pending_one(document):
    # Arrange
    target = LoginSession.from_document

    # Act
    session = target(document)

    # Assert
    assert session is None


def test_should_write_the_four_fields_when_a_pending_login_is_saved():
    # Arrange
    target = LoginSession(URL, NOW, NOW + timedelta(minutes=10), LoginState.PENDING)

    # Act
    document = target.to_document()

    # Assert
    assert document == {
        "url": URL,
        "started_at": "2026-11-09T09:00:00Z",
        "deadline": "2026-11-09T09:10:00Z",
        "state": "pending",
    }
