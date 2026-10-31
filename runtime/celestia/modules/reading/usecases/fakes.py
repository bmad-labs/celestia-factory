"""Test fakes for the reading use cases."""


class FakeRecords:
    """A record store in memory: one list of records per path, answered oldest first."""

    def __init__(self, files: dict[str, list] | None = None) -> None:
        self.files = {path: list(records) for path, records in (files or {}).items()}
        self.queried: list[str] = []

    def records(self, path):
        self.queried.append(path)
        return list(self.files.get(path, []))

    def tail(self, path, count):
        self.queried.append(path)
        return self.files.get(path, [])[-count:] if count else []
