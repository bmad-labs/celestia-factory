"""Test fakes for the memory use cases."""


class FakeRecords:
    """A record store in memory: one list of records per path, answered oldest first."""

    def __init__(self, files: dict[str, list] | None = None) -> None:
        self.files = {path: list(records) for path, records in (files or {}).items()}
        self.queried: list[str] = []
        self.appended: list[tuple[str, object]] = []

    def append(self, path, record):
        self.appended.append((path, record))
        self.files.setdefault(path, []).append(record)
        return record

    def records(self, path):
        self.queried.append(path)
        return list(self.files.get(path, []))

    def tail(self, path, count):
        self.queried.append(path)
        return self.files.get(path, [])[-count:] if count else []
