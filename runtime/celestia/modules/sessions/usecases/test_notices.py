from datetime import UTC, datetime

from celestia.modules.control.usecases.fakes import FakeBus
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.modules.sessions.usecases.notices import send_notice
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.epic_restart import epic_restart_notice
from celestia.shared.domain.rules.inbox import inbox_log, notice, summary

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
DM = make_session(
    "delivery-manager", Role.DELIVERY_MANAGER, "s-dm", 41001, display_name="Ganyu", status=SessionStatus.IDLE
)


def test_should_shorten_the_restart_notice_to_the_inbox_limit():
    # Arrange
    records = FakeRecords()
    long_text = f"{epic_restart_notice('epic-7')} {epic_restart_notice('epic-7')}"
    item = notice(
        "delivery-manager",
        "runner:notice:epic-restart:epic-7:7-4:delivery-manager",
        "epic-7",
        long_text,
        NOW,
    )

    # Act
    send_notice(records, FakeBus(), DM, item, "epic-restart")

    # Assert
    [saved] = records.records(inbox_log("delivery-manager"))
    assert saved.fields["summary"] == summary(long_text)
    assert len(saved.fields["summary"]) == 200
