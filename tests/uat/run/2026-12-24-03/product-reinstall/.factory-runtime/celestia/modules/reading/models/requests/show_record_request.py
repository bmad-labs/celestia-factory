from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

GIVE_ID_OR_PATH = "Give `record` with `id`, or `path`"


@dataclass(frozen=True)
class ShowRecordRequest:
    """`agent.records.show`: one record of a named log by its id, or one snapshot file by its path."""

    record: str | None = None
    id: str | None = None
    path: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> ShowRecordRequest:
        """One of the two shapes, never both and never neither."""
        record, record_id, path = params.get("record"), params.get("id"), params.get("path")
        if path is not None and (record is not None or record_id is not None):
            raise FactoryError(ErrorCode.INPUT_INVALID, GIVE_ID_OR_PATH)
        if path is None and (record is None or record_id is None):
            raise FactoryError(ErrorCode.INPUT_INVALID, GIVE_ID_OR_PATH)
        return cls(
            None if record is None else str(record),
            None if record_id is None else str(record_id),
            None if path is None else str(path),
        )
