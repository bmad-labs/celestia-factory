"""Test fakes for the help use cases: a journal, a record store and the clocks."""

from datetime import UTC, datetime, timedelta

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository


class FakeJournal:
    def note(self, path):
        pass


class FakeClock:
    """A clock the test moves: wall time and awake time are set apart, so a sleep needs no suspend."""

    def __init__(self, now: datetime = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)) -> None:
        self.wall = now
        self.awake = timedelta(0)
        self.asked: list[datetime] = []

    def now(self) -> datetime:
        return self.wall

    def monotonic(self) -> float:
        return 0.0

    def awake_since(self, moment: datetime) -> AwakeDuration:
        self.asked.append(moment)
        return AwakeDuration(self.awake.total_seconds())


def repository(factory_root, now: datetime) -> JsonlRecordRepository:
    return JsonlRecordRepository(factory_root, FakeJournal(), JsonschemaValidator(), lambda: now)
