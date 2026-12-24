"""Test fakes for the talk use cases."""

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeRecords:
    """The record store's request-id contract, in memory: same fields repeat returns the first record,
    different fields raise `CF104`, and `records` answers one path only."""

    def __init__(self):
        self.files: dict[str, list] = {}
        self._first = {}

    def append(self, path, record):
        first = self._first.get((path, record.request_id))
        if first is not None:
            if first.same_content(record):
                return first
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{path}: request id {record.request_id} was used with different input",
            )
        self._first[(path, record.request_id)] = record
        self.files.setdefault(path, []).append(record)
        return record

    def records(self, path):
        return list(self.files.get(path, []))

    def log_paths(self, pattern):
        return ()

    def tail(self, path, count):
        return self.files.get(path, [])[-count:]

    def find_by_request_id(self, path, request_id):
        return self._first.get((path, request_id))


class FakeSnapshots:
    """Snapshot documents by name, as `contacts.json` is replaced whole."""

    def __init__(self, documents=None):
        self.documents = dict(documents or {})
        self.replaced = []

    def read(self, name):
        return self.documents.get(name)

    def replace(self, name, document):
        self.replaced.append(name)
        self.documents[name] = dict(document)


class FakeConfig:
    """A `Config` the test built: `load` answers it, so the seed reads the Terms without a file."""

    def __init__(self, config):
        self.config = config

    def load(self):
        return self.config
