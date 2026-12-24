"""Test fakes for the metering use cases."""

from celestia.shared.domain.entities.meter import MeterReading, MeterState


class FakeMeters:
    """The readings on disk; `error` makes `save` raise while it is set."""

    def __init__(self, readings=(), error: Exception | None = None):
        self.saved: list[MeterReading] = list(readings)
        self.error = error
        self.saves = 0

    def readings(self):
        return list(self.saved)

    def save(self, reading):
        self.saves += 1
        if self.error is not None:
            raise self.error
        self.saved = [old for old in self.saved if old.session_id != reading.session_id] + [reading]


class FakeBaselines:
    """The `registry/meter.json` document as the runner last wrote it."""

    def __init__(self, state: MeterState | None = None):
        self.state = state
        self.saves = 0

    def read(self):
        return self.state

    def save(self, state):
        self.saves += 1
        self.state = state
